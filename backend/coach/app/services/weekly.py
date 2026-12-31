"""Drafts everyone's next week on Sunday afternoon, where they are. It's only a draft: it
waits in their chat until they approve it."""

import asyncio
import logging
from dataclasses import dataclass
from datetime import date, timedelta

from pymongo.asynchronous.database import AsyncDatabase

from .. import repositories
from ..agents.llm import CallModel
from ..agents.planner import draft_next_week
from ..models import local_now, now
from .answering import one_at_a_time
from .errors import StillAnswering, Unavailable
from .limits import check_budget

log = logging.getLogger("uvicorn.error")

SUNDAY = 6
FROM_HOUR = 16
MAX_TRIES = 3  # per person each week, an hour apart
AT_ONCE = 4  # people


@dataclass
class Result:
    drafted: int = 0
    skipped: int = 0  # nothing to do for them, or not yet
    failed: int = 0


def _ending_week() -> date | None:
    """The first day of the week that is on its last afternoon somewhere in the world."""
    for offset in range(-12, 15):  # every time zone's distance from UTC, in hours
        local = now() + timedelta(hours=offset)
        if local.weekday() == SUNDAY and local.hour >= FROM_HOUR:
            return local.date() - timedelta(days=SUNDAY)
    return None


async def _is_wanted(db: AsyncDatabase, user_id: str, next_week: date) -> bool:
    user = await repositories.get_user(db, user_id)
    if not user or not user.ai_consent_at or not user.weekly_plans:
        return False
    if await repositories.get_active_plan(db, user_id, next_week):
        return False
    # A draft they never saw was left behind by a run that stopped halfway.
    newest = await repositories.get_newest_version(db, user_id, next_week)
    return not newest or not await repositories.was_shown(db, user_id, newest.id)


async def _draft_for(
    db: AsyncDatabase, user_id: str, week: date, model: CallModel
) -> bool:
    """Whether they got a draft. Skips people it isn't time for, or who don't need one."""
    profile = await repositories.get_profile(db, user_id)
    if not profile:
        return False
    local = local_now(profile.timezone)
    if local.date() != week + timedelta(days=SUNDAY) or local.hour < FROM_HOUR:
        return False
    async with one_at_a_time(db, user_id):  # they may be chatting right now
        if not await _is_wanted(db, user_id, week + timedelta(days=7)):
            return False
        await check_budget(db)
        if not await repositories.start_weekly_try(db, user_id, week, MAX_TRIES):
            return False
        await draft_next_week(db, user_id, profile.timezone, model)
        return True


async def draft_weekly_plans(db: AsyncDatabase, model: CallModel) -> Result:
    """Safe to run as often as you like: nobody gets two drafts for the same week.

    Only people with a saved plan for this week get one. So if someone ignores a draft,
    the next one comes after they save a plan again."""
    result = Result()
    week = _ending_week()
    if not week:
        return result
    limit = asyncio.Semaphore(AT_ONCE)
    out_of_money = False

    async def run(user_id: str) -> None:
        nonlocal out_of_money
        async with limit:
            if out_of_money:
                result.skipped += 1
                return
            try:
                if await _draft_for(db, user_id, week, model):
                    result.drafted += 1
                else:
                    result.skipped += 1
            except StillAnswering:  # the next run will get to them
                result.skipped += 1
            except Unavailable:
                out_of_money = True
                result.skipped += 1
            except Exception as error:  # one person's failure mustn't stop the others
                # Its text can hold part of an answer, so it stays out of the log.
                log.warning("Could not draft a weekly plan: %s", type(error).__name__)
                result.failed += 1

    people = await repositories.people_with_active_plan(db, week)
    await asyncio.gather(*(run(user_id) for user_id in people))
    return result
