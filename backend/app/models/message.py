from datetime import datetime
from typing import Literal

from pydantic import Field

from .common import Document, Text, now


class Message(Document):
    user_id: str
    role: Literal["user", "assistant"]
    text: Text
    plan_id: str | None = None  # the draft this message showed
    created_at: datetime = Field(default_factory=now)
