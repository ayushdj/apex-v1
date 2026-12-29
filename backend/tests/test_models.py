import pytest
from pydantic import ValidationError

from app.models import Exercise, Profile, WeekPlan
from tests.sample import week


def test_accepts_a_full_week():
    plan = WeekPlan.model_validate(week())
    assert len(plan.days) == 7
    assert plan.days[6].sessions == []


def _not_monday(w):
    w["weekStart"] = "2026-12-29"


def _missing_day(w):
    w["days"].pop()


def _repeated_day(w):
    w["days"][6]["date"] = w["days"][5]["date"]


def _strength_without_exercises(w):
    w["days"][0]["sessions"][0]["exercises"] = []


def _zero_weight(w):
    w["days"][0]["sessions"][0]["exercises"][0]["weight"]["value"] = 0


def _unknown_field(w):
    w["days"][0]["sessions"][0]["mood"] = "great"


@pytest.mark.parametrize(
    "spoil",
    [
        _not_monday,
        _missing_day,
        _repeated_day,
        _strength_without_exercises,
        _zero_weight,
        _unknown_field,
    ],
)
def test_rejects_a_bad_week(spoil):
    w = week()
    spoil(w)
    with pytest.raises(ValidationError):
        WeekPlan.model_validate(w)


def test_rejects_an_unknown_timezone():
    with pytest.raises(ValidationError):
        Profile(user_id="u", timezone="Mars/Olympus")


def test_exercise_has_reps_or_seconds():
    assert Exercise(name="Plank", sets=3, seconds=30).reps is None
    for amounts in ({}, {"reps": 8, "seconds": 30}):
        with pytest.raises(ValidationError):
            Exercise(name="Plank", sets=3, **amounts)
