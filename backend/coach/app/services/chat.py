"""Chatting with the coach. How it answers is in `agents/planner`."""

from dataclasses import dataclass
from datetime import datetime

from pymongo.asynchronous.database import AsyncDatabase

from .. import repositories
from ..agents.llm import CallModel
from ..agents.planner import Reply, respond
from ..models import Message, Plan
from .answering import one_at_a_time
from .errors import ConsentNeeded
from .limits import check_limits
from .me import get_me

PAGE = 30  # messages sent at a time


@dataclass
class History:
    messages: list[Message]  # oldest first
    plans: dict[str, Plan]  # the drafts they showed, by ID, as they are now
    has_more: bool  # there are older ones
    answering: bool  # the coach is still working on the last message


async def get_history(
    db: AsyncDatabase, user_id: str, before: datetime | None = None
) -> History:
    # First, so a reply that lands now isn't missed.
    answering = await repositories.is_answering(db, user_id)
    found = await repositories.recent_messages(db, user_id, PAGE + 1, before)
    messages = found[-PAGE:]
    plan_ids = [m.plan_id for m in messages if m.plan_id]
    return History(
        messages=messages,
        plans=await repositories.get_plans(db, user_id, plan_ids),
        has_more=len(found) > PAGE,
        answering=answering,
    )


async def send(
    db: AsyncDatabase, user_id: str, text: str, timezone: str, model: CallModel
) -> Reply:
    """Has the coach answer a message, if the person may write one now."""
    async with one_at_a_time(db, user_id):
        user = await get_me(db, user_id)
        if not user.ai_consent_at:
            raise ConsentNeeded("Allow AI coaching first, so Apex can answer you.")
        await check_limits(db, user_id)
        return await respond(db, user_id, text, timezone, model)
