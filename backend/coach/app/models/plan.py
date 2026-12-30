from datetime import datetime, timedelta
from typing import Literal

from pydantic import Field, model_validator

from .common import (
    AssignedId,
    BodyPart,
    Day,
    Document,
    Intensity,
    Model,
    SessionType,
    Text,
    Weekday,
    new_id,
    now,
)
from .profile import Weight


class PlannedWeight(Weight):
    is_estimate: bool = False


class Exercise(Model):
    id: AssignedId = Field(default_factory=new_id)
    name: Text
    sets: int = Field(gt=0)
    reps: int | None = Field(default=None, gt=0)
    seconds: int | None = Field(default=None, gt=0)  # for holds, such as a plank
    weight: PlannedWeight | None = None
    notes: Text | None = None

    @model_validator(mode="after")
    def _reps_or_seconds(self):
        if (self.reps is None) == (self.seconds is None):
            raise ValueError("give either reps or seconds, not both")
        return self


class Session(Model):
    id: AssignedId = Field(default_factory=new_id)
    type: SessionType
    title: Text
    minutes: int = Field(gt=0)
    intensity: Intensity
    focus: list[BodyPart] = []
    exercises: list[Exercise] = []

    @model_validator(mode="after")
    def _strength_has_exercises(self):
        if self.type == "strength" and not self.exercises:
            raise ValueError("a strength session needs at least one exercise")
        return self


class PlanDay(Model):
    date: Day
    sessions: list[Session] = []  # empty means a rest day


class DraftDay(Model):
    day: Weekday
    sessions: list[Session] = []


class WeekDraft(Model):
    """What the agent writes: a new week, or only the days to change in one.
    It names weekdays, because models make mistakes when matching dates to them."""

    week_start: Day
    summary: Text
    days: list[DraftDay]


class WeekPlan(Model):
    """A complete week."""

    week_start: Day
    summary: Text
    days: list[PlanDay]

    @model_validator(mode="after")
    def _is_one_full_week(self):
        if self.week_start.weekday() != 0:
            raise ValueError("weekStart must be a Monday")
        expected = [self.week_start + timedelta(days=i) for i in range(7)]
        if [d.date for d in self.days] != expected:
            raise ValueError("days must be the 7 dates from weekStart, in order")
        return self


class Plan(WeekPlan, Document):
    user_id: str
    version: int = Field(ge=1)
    replaces_plan_id: str | None = None
    status: Literal["draft", "active", "replaced"] = "draft"
    created_at: datetime = Field(default_factory=now)
    approved_at: datetime | None = None
