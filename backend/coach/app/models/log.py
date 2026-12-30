from datetime import datetime

from pydantic import Field

from .common import Day, Document, now


class Log(Document):
    user_id: str
    plan_id: str
    date: Day
    session_id: str
    exercise_id: str | None = None  # empty for sessions without exercises
    completed_at: datetime = Field(default_factory=now)
