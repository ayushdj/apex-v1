from typing import Literal

from pydantic import Field

from .common import Day, Document


class ActiveCount(Document):
    """How many people used Apex in one day or week. It isn't linked to anyone."""

    period: Literal["day", "week"]
    start: Day  # weeks start on Monday
    people: int = Field(ge=0)
