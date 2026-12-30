"""Adding to someone's chat."""

from pymongo.asynchronous.database import AsyncDatabase

from .. import repositories
from ..models import Message
from .errors import NotAllowed


async def add_message(
    db: AsyncDatabase, user_id: str, role: str, text: str, plan_id: str | None = None
) -> Message:
    if plan_id and not await repositories.get_plan(db, user_id, plan_id):
        raise NotAllowed("That plan doesn't exist.")
    return await repositories.add_message(
        db, Message(user_id=user_id, role=role, text=text, plan_id=plan_id)
    )
