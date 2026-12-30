"""Reports about the coach's answers."""

from pymongo.asynchronous.database import AsyncDatabase

from .. import repositories
from ..models import ReportReason
from .errors import NotAllowed


async def add_report(
    db: AsyncDatabase, user_id: str, message_id: str, reason: ReportReason
) -> None:
    """Reports one of the coach's answers. Reporting it again changes the reason."""
    if not await repositories.get_answer(db, user_id, message_id):
        raise NotAllowed("That answer doesn't exist.")
    await repositories.add_report(db, user_id, message_id, reason)
