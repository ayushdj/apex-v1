from datetime import datetime
from typing import Literal

from pydantic import Field

from .common import Document, now

ReportReason = Literal["unsafe", "wrong", "offensive", "other"]


class Report(Document):
    """A coach's answer that a user said was bad."""

    user_id: str
    message_id: str
    reason: ReportReason
    created_at: datetime = Field(default_factory=now)
