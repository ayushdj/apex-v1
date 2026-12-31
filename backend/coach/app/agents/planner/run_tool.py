"""Runs the tools the model asks for."""

import json
import re
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from pydantic import ValidationError
from pymongo.asynchronous.database import AsyncDatabase

from ... import repositories
from ...models import (
    WEEKDAYS,
    Plan,
    PlanDay,
    Profile,
    ProfileFields,
    WeekDraft,
    WeekPlan,
    local_now,
)
from ...services.errors import NotAllowed
from ...services.plans import get_shown_draft, propose_plan, save_plan
from ...services.progress import Progress, exercise_key, get_progress
from .context import HISTORY, without_ids
from .rules import (
    find_early_raises,
    find_jumps,
    find_problems,
    find_raises,
    find_surprises,
)


@dataclass
class Reply:
    text: str
    draft: Plan | None = None  # a new draft, to show with the text
    saved: Plan | None = None  # a plan that was saved this turn


NUMBER = r"\d+(?:\.\d+)?"


async def _said(db: AsyncDatabase, user_id: str) -> str:
    """The user's recent messages."""
    recent = await repositories.recent_messages(db, user_id, HISTORY)
    return " ".join(m.text for m in recent if m.role == "user")


def _numbers(said: str) -> set[float]:
    return {float(n) for n in re.findall(NUMBER, said)}


def _weights(said: str) -> set[tuple[float, str]]:
    """Only numbers with a unit, so that "60 minutes" isn't taken for 60 lb."""
    found = re.findall(rf"({NUMBER})[\s-]*(lb|pound|kg|kilo)", said.lower())
    return {(float(n), "lb" if unit in ("lb", "pound") else "kg") for n, unit in found}


def _guessed_lifts(
    fields: ProfileFields, profile: Profile | None, given: set[float]
) -> list[str]:
    """Lifts whose weight the user never gave. Models make these up."""
    known = profile.current_lifts if profile else []
    return [
        x.exercise
        for x in fields.current_lifts
        if x.weight and x.weight.value not in given and x not in known
    ]


EQUIPMENT = {"barbell", "dumbbell", "cable", "machine", "kettlebell"}


def _mark_estimates(
    week: WeekPlan, profile: Profile, given: set[float], progress: Progress
) -> None:
    """A weight is an estimate unless it is based on something the user told us, or on
    a weight they ticked."""
    known = {
        word
        for x in profile.current_lifts
        if x.weight
        for word in x.exercise.lower().split()
    } - EQUIPMENT
    for day in week.days:
        for session in day.sessions:
            for e in session.exercises:
                lift = progress.lifts.get(exercise_key(e.name))
                if e.weight and lift and lift.done and lift.done.weight:
                    e.weight.is_estimate = False
                elif e.weight and not known & set(e.name.lower().split()):
                    e.weight.is_estimate |= e.weight.value not in given


def _outline(week: WeekPlan) -> dict:
    return without_ids(week.model_dump(include={"week_start", "days"}))


async def _fill_in_week(
    db: AsyncDatabase, user_id: str, draft: WeekDraft, newest: Plan | None
) -> WeekPlan:
    """Adds the days the model left out, from the version it is changing."""
    dates = {
        name: draft.week_start + timedelta(days=i) for i, name in enumerate(WEEKDAYS)
    }
    days = {
        dates[d.day]: PlanDay(date=dates[d.day], sessions=d.sessions)
        for d in draft.days
    }
    if len(days) != len(draft.days):
        raise NotAllowed("Each day can appear only once.")
    if not newest or newest.week_start != draft.week_start:
        newest = await get_shown_draft(db, user_id)
    if not newest or newest.week_start != draft.week_start:
        newest = await repositories.get_active_plan(db, user_id, draft.week_start)
    if newest:
        days = {d.date: d for d in newest.days} | days
    elif missing := [name for name in WEEKDAYS if dates[name] not in days]:
        raise NotAllowed(f"A new week needs all 7 days. Missing: {missing}")
    return WeekPlan(
        week_start=draft.week_start,
        summary=draft.summary,
        days=[days[date] for date in sorted(days)],
    )


async def _has_written_this_week(db: AsyncDatabase, user_id: str, today: datetime) -> bool:
    monday = today.date() - timedelta(days=today.weekday())
    start = datetime.combine(monday, time(), today.tzinfo)
    return await repositories.has_written_since(db, user_id, start)


async def run_tool(
    db: AsyncDatabase,
    user_id: str,
    timezone: str,
    call: dict,
    reply: Reply,
    only_week: date | None = None,
) -> dict:
    """Runs one tool. Problems go back to the model so it can fix them.

    With `only_week`, the person isn't there: the model may only draft that week."""
    name = call["function"]["name"]
    try:
        args = json.loads(call["function"].get("arguments") or "{}")
        if not isinstance(args, dict):
            return {"error": "Arguments must be a JSON object."}

        if only_week and name != "propose_plan":
            return {"error": "Only propose_plan can be used now. The person isn't here."}

        if name == "update_profile":
            # Models often send null for "no change", so don't let it erase facts.
            fields = ProfileFields.model_validate(
                {k: v for k, v in args.items() if v is not None}
            )
            if guessed := _guessed_lifts(
                fields,
                await repositories.get_profile(db, user_id),
                _numbers(await _said(db, user_id)),
            ):
                return {
                    "error": "Not saved. The user never gave these weights. Send the "
                    "lifts again without a weight. If they wrote a weight in words, "
                    "ask them for the number.",
                    "problems": guessed,
                }
            await repositories.update_profile(db, user_id, fields)
            return {"ok": True}

        if name == "propose_plan":
            draft = WeekDraft.model_validate(without_ids(args))
            if only_week and draft.week_start != only_week:
                raise NotAllowed(f"Only the week that starts {only_week} can be drafted now.")
            week = await _fill_in_week(db, user_id, draft, reply.draft)
            profile = await repositories.set_timezone(db, user_id, timezone)
            progress = await get_progress(db, user_id, timezone)
            said = await _said(db, user_id)
            _mark_estimates(week, profile, _numbers(said), progress)
            waiting = reply.draft or await get_shown_draft(db, user_id)
            if waiting and _outline(waiting) == _outline(week):
                return {
                    "error": "Nothing changed, so there is no new draft. The last "
                    "one is still waiting. Just answer the user."
                }
            here = local_now(timezone)
            today = here.date()
            problems = find_problems(week, profile, today)
            if only_week and not await _has_written_this_week(db, user_id, here):
                problems += find_raises(week, progress)
            if jumps := find_jumps(week, profile, progress, _weights(said)):
                problems += jumps + [
                    "If the user asked for one of these weights, ask them for the "
                    "number with lb or kg."
                ]
            if problems:
                return {"error": "Draft not created. Fix these.", "problems": problems}
            reply.draft = await propose_plan(db, user_id, week)
            result = {
                "ok": True,
                "status": "Draft created, NOT saved. The app will show it under "
                "your reply. Ask whether to save it.",
            }
            surprises = find_surprises(week, profile)
            if surprises := surprises + find_early_raises(week, progress, today):
                result["check"] = surprises
                result["status"] += (
                    " Unless the user asked for the differences in `check`, fix them "
                    "now by calling propose_plan again."
                )
            return result

        if name == "save_plan":
            draft = await get_shown_draft(db, user_id)
            if not draft or reply.draft:
                return {
                    "error": "Not saved. There is no draft the user has seen and "
                    "approved. Show them the draft and wait for their answer."
                }
            reply.saved = await save_plan(db, user_id, draft.id)
            return {"ok": True, "status": "Saved. It is now their active plan."}

        return {"error": f"There is no tool called {name}."}
    except json.JSONDecodeError as error:
        return {"error": f"Arguments weren't valid JSON: {error}"}
    except ValidationError as error:
        problems = [
            f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in error.errors()
        ]
        return {"error": "Invalid arguments. Fix these.", "problems": problems[:10]}
    except NotAllowed as error:
        return {"error": str(error)}
