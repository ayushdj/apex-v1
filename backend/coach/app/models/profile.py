from datetime import datetime
from typing import Literal

from pydantic import Field

from .common import (
    Document,
    Intensity,
    Model,
    SessionType,
    Text,
    Timezone,
    Weekday,
    now,
)


class Weight(Model):
    value: float = Field(gt=0)
    unit: Literal["lb", "kg"]


class Activity(Model):
    """Something done every week anyway, such as a dance class or a match."""

    name: Text
    type: SessionType
    days: list[Weekday]
    minutes: int = Field(gt=0)
    intensity: Intensity


class Lift(Model):
    exercise: Text
    weight: Weight | None = None  # empty until the user says how much


class ProfileFields(Model):
    goals: list[Text] = []
    diet: Text | None = None
    activities: list[Activity] = []
    available_days: list[Weekday] = []
    equipment: list[Text] = []
    injuries: list[Text] = []
    current_lifts: list[Lift] = []


class Profile(ProfileFields, Document):
    user_id: str
    timezone: Timezone = "UTC"  # set by the user's device, not by the agent
    updated_at: datetime = Field(default_factory=now)
