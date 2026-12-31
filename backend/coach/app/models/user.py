from datetime import datetime
from typing import Literal

from pydantic import Field

from .common import Day, Document, Model, Text, now


class SignIn(Model):
    provider: Literal["google"]
    provider_id: Text


class WeeklyTries(Model):
    week: Day  # the first day of the week the job ran in
    count: int


class User(Document):
    name: str
    email: Text
    sign_ins: list[SignIn] = Field(min_length=1)
    created_at: datetime = Field(default_factory=now)
    ai_consent_at: datetime | None = None  # when they agreed to share data with the AI
    weekly_plans: bool = True  # draft their next week every Sunday
    weekly_tries: WeeklyTries | None = None
    last_active_at: datetime | None = None  # when they last used the app, within an hour
    active_before: datetime | None = None  # the last time before that day, in UTC
