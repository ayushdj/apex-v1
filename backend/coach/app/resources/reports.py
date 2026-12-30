"""/reports: telling whoever runs Apex about a bad answer."""

from fastapi import APIRouter
from pydantic import Field

from ..models import ReportReason
from ..models.common import Model
from ..services import reports as service
from .dependencies import Db, UserId

router = APIRouter()


class BadAnswer(Model):
    message_id: str = Field(max_length=64)
    reason: ReportReason


@router.post("/reports", status_code=204)
async def report(body: BadAnswer, db: Db, user_id: UserId) -> None:
    """Reports one of the coach's answers, for whoever runs Apex to read."""
    await service.add_report(db, user_id, body.message_id, body.reason)
