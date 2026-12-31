"""Building blocks shared by the data formats. Field names are camelCase in the
database."""

from datetime import date, datetime, timezone
from typing import Annotated, Literal, get_args
from uuid import uuid4
from zoneinfo import ZoneInfo, available_timezones

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    StringConstraints,
)
from pydantic.alias_generators import to_camel
from pydantic.json_schema import SkipJsonSchema


def new_id() -> str:
    return uuid4().hex


def now() -> datetime:
    """The current time, at the millisecond precision MongoDB keeps."""
    t = datetime.now(timezone.utc)
    return t.replace(microsecond=t.microsecond // 1000 * 1000)


def local_now(timezone: str) -> datetime:
    """The current time where someone is."""
    return now().astimezone(ZoneInfo(timezone))


def _known_timezone(name: str) -> str:
    if name not in available_timezones():
        raise ValueError(f"unknown time zone: {name}")
    return name


Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Weekday = Literal["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
WEEKDAYS: tuple[Weekday, ...] = get_args(Weekday)
Intensity = Literal["low", "medium", "high"]
# Broad on purpose. The session's title says which kind, such as "Easy 5K run".
SessionType = Literal[
    "strength",
    "cardio",
    "hiit",
    "dance",
    "sports",
    "yoga",
    "pilates",
    "walking",
    "mobility",
]
BodyPart = Literal[
    "legs", "chest", "back", "shoulders", "arms", "core", "full body"
]
Timezone = Annotated[str, AfterValidator(_known_timezone)]
# An ID the backend assigns, so it is left out of what the agent is asked to write.
AssignedId = SkipJsonSchema[str]
# A calendar day, stored as "2026-12-28" so time zones can't shift it.
Day = Annotated[date, PlainSerializer(date.isoformat, return_type=str)]


class Model(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel, populate_by_name=True, extra="forbid"
    )


class Document(Model):
    id: str = Field(default_factory=new_id, alias="_id")

    def to_db(self) -> dict:
        return self.model_dump(by_alias=True, exclude_none=True)
