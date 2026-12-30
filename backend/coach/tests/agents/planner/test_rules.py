from datetime import date

import pytest

from app.agents.planner.rules import find_problems, find_surprises
from app.models import Activity, Profile, WeekPlan
from tests.sample import week

TODAY = date(2026, 12, 25)
SALSA = Activity(name="Salsa", type="dance", days=["Mon"], minutes=60, intensity="high")


def problems(w, today=TODAY, activities=()):
    profile = Profile(user_id="u", activities=list(activities))
    return find_problems(WeekPlan.model_validate(w), profile, today)


def test_a_sensible_week_passes():
    assert problems(week()) == []


def test_needs_a_rest_day():
    w = week()
    for day in w["days"]:
        day["sessions"] = day["sessions"] or w["days"][1]["sessions"]
    assert any("rest day" in p for p in problems(w))


def test_no_heavy_legs_the_day_before_dance():
    w = week()
    w["days"][0]["sessions"][0]["intensity"] = "high"
    assert any("Lower body" in p for p in problems(w))
    w["days"][0]["sessions"][0]["focus"] = ["chest"]
    assert problems(w) == []


@pytest.mark.parametrize(
    ("kind", "allowed"),
    [("sports", False), ("hiit", False), ("yoga", True), ("walking", True)],
)
def test_which_types_rule_out_heavy_legs_the_day_before(kind, allowed):
    w = week()
    w["days"][0]["sessions"][0]["intensity"] = "high"
    w["days"][1]["sessions"][0] |= {"type": kind, "title": "Something"}
    assert (problems(w) == []) == allowed


def test_flags_differences_from_the_usual_week():
    soccer = Activity(name="Soccer", type="sports", days=["Wed"], minutes=60, intensity="high")
    run = Activity(name="Run club", type="cardio", days=["Tue"], minutes=40, intensity="low")
    profile = Profile(user_id="u", activities=[soccer, run], available_days=["Mon"])

    def flagged(sessions_by_day):
        w = week()
        for i, kinds in sessions_by_day.items():
            w["days"][i]["sessions"] = [
                {"type": k, "title": k, "minutes": 30, "intensity": "low"} for k in kinds
            ]
        return find_surprises(WeekPlan.model_validate(w), profile)

    assert flagged({1: ["cardio"], 2: ["sports"], 5: ["walking"]}) == []
    assert len(flagged({1: [], 2: ["sports"]})) == 1  # no run club
    assert len(flagged({1: ["cardio"], 2: [], 3: ["sports"]})) == 2  # soccer moved
    assert len(flagged({1: ["cardio"], 2: ["sports"], 5: ["yoga"]})) == 1  # not free


def test_heavy_legs_on_sunday_before_a_usual_monday_dance():
    w = week()
    legs = w["days"][0]["sessions"][0] | {"intensity": "high"}
    w["days"][0]["sessions"] = []
    w["days"][6]["sessions"] = [legs]
    assert problems(w) == []
    assert problems(w, activities=[SALSA])


def test_rejects_a_week_that_is_over():
    assert problems(week(), today=date(2027, 1, 3)) == []
    assert problems(week(), today=date(2027, 1, 4))
