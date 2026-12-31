"""How ticks shape the next week, with a scripted stand-in for the model."""

from datetime import date, timedelta

import pytest

from app.agents.planner import respond
from app.agents.planner.context import describe_progress
from app.models import Exercise, Profile, WeekPlan
from app.agents.planner.rules import find_jumps
from app.services.progress import Lift, Progress, SessionReview, WeekReview, exercise_key
from tests.sample import as_draft, week
from tests.scripted_model import Script, ask_tool, say
from tests.services.test_progress import save, tick

ME = "user_1"
ZONE = "America/New_York"
MONDAY = date.today() + timedelta(days=7 - date.today().weekday())  # next week


async def propose(db, weight, text="It felt fine, plan next week", start=MONDAY):
    """The coach's draft with this squat weight, and what its tool answered."""
    plan = as_draft(week(start=start, squat_weight=weight))
    script = Script(ask_tool("propose_plan", plan), say("Save it?"))
    reply = await respond(db, ME, text, ZONE, script)
    return reply.draft, script


async def trained(db, weeks_ago=2, weight=40):
    """A saved week in which the squats were ticked."""
    start = MONDAY - timedelta(weeks=weeks_ago)
    await tick(db, await save(db, week(start=start, squat_weight=weight)), "Goblet squat")


async def test_the_coach_is_told_what_was_ticked(db):
    await trained(db)
    _, script = await propose(db, 45)
    told = script.seen[0][0][0]["content"].split("## Right now")[1]
    assert "Last week:" in told
    assert "Mon Lower body: partly done. Did Goblet squat 3x8 at 40 lb. Not ticked: Push-up" in told
    assert "Tue Dance class: not ticked" in told
    assert f"Goblet squat 3x8 at 40 lb on {MONDAY - timedelta(weeks=2)}" in told
    assert "Push-up: never ticked" in told


async def test_one_step_up_is_allowed_and_is_not_a_guess(db):
    await trained(db)
    draft, script = await propose(db, 45)
    weight = draft.days[0].sessions[0].exercises[0].weight
    assert (weight.value, weight.is_estimate) == (45, False)
    assert "check" not in script.result()


async def test_a_big_jump_goes_back_to_the_model(db):
    await trained(db)
    draft, script = await propose(db, 60, "Felt easy, plan 60 minutes a day")  # not 60 lb
    assert draft is None
    problems = script.result()["problems"]
    assert "from 40 lb to 60 lb" in problems[0] and "most is 45 lb" in problems[0]
    assert "with lb or kg" in problems[1]


@pytest.mark.parametrize("text", ["Use 60 lb for squats", "squat 60lbs please", "60 pounds"])
async def test_a_weight_the_user_asked_for_is_allowed(db, text):
    await trained(db)
    assert (await propose(db, 60, text))[0]


async def test_a_weight_that_was_not_ticked_is_not_built_on(db):
    await trained(db, weeks_ago=3, weight=40)
    later = await save(db, week(start=MONDAY - timedelta(weeks=2), squat_weight=45))
    await tick(db, later, "Dance class")  # but not the squats
    draft, script = await propose(db, 50)
    assert draft is None and "most is 45 lb" in script.result()["problems"][0]
    draft, script = await propose(db, 45)
    assert draft and "check" not in script.result()


async def test_raising_an_unticked_weight_is_checked(db):
    await save(db, week(start=MONDAY - timedelta(weeks=2), squat_weight=40))
    draft, script = await propose(db, 45)
    assert draft and "wasn't ticked last time" in script.result()["check"][0]


async def test_after_a_long_break_the_same_weight_is_checked(db):
    await trained(db, weeks_ago=4)
    draft, script = await propose(db, 40)
    assert draft and "isn't lighter" in script.result()["check"][0]
    _, script = await propose(db, 35)
    assert "check" not in script.result()


async def test_nothing_is_compared_for_a_new_person(db):
    draft, script = await propose(db, 200)
    assert draft and "check" not in script.result()
    assert "no saved plan to compare with" in script.seen[0][0][0]["content"]


def lift(value, unit):
    return Exercise(name="Goblet squat", sets=3, reps=8, weight={"value": value, "unit": unit})


@pytest.mark.parametrize(
    "last, new, allowed",
    [
        ((40, "lb"), 45, True),
        ((40, "lb"), 46, False),
        ((100, "lb"), 110, True),  # 10% is more than a step
        ((100, "lb"), 112, False),
        ((20, "kg"), 49, True),  # 44 lb and a step
        ((20, "kg"), 55, False),
        ((40, "lb"), 20, True),  # lighter is always fine
    ],
)
def test_how_far_a_weight_may_go_up(last, new, allowed):
    done = Lift("Goblet squat", done=lift(*last), done_on=MONDAY)
    progress = Progress([], {exercise_key("Goblet squats"): done}, MONDAY)
    plan = WeekPlan.model_validate(week(squat_weight=new))
    assert (find_jumps(plan, Profile(user_id=ME), progress, set()) == []) is allowed


def test_a_weight_in_the_profile_only_counts_for_that_exercise():
    done = Lift("Goblet squat", done=lift(40, "lb"), done_on=MONDAY)
    progress = Progress([], {exercise_key("Goblet squat"): done}, MONDAY)
    plan = WeekPlan.model_validate(week(squat_weight=135))
    for name, allowed in (("Deadlift", False), ("Goblet squats", True)):
        known = {"exercise": name, "weight": {"value": 135, "unit": "lb"}}
        profile = Profile(user_id=ME, current_lifts=[known])
        assert (find_jumps(plan, profile, progress, set()) == []) is allowed


def test_empty_weeks_and_days_that_are_often_left_are_pointed_out():
    today = date(2026, 12, 28)

    def review(weeks_ago, *finished):
        start = today - timedelta(weeks=weeks_ago)
        sessions = [
            SessionReview(start + timedelta(days=i), title, title in finished, [], [])
            for i, title in ((0, "Run"), (3, "Yoga"))
        ]
        return WeekReview(start, sessions)

    weeks = [review(3, "Run"), review(2, "Run"), review(1)]
    told = "\n".join(describe_progress(Progress(weeks, {}, date(2026, 12, 14)), today))
    assert "Last week: NOTHING ticked. It had Mon Run, Thu Yoga." in told
    assert "Days they often leave: Thu in 2 weeks." in told  # an empty week isn't a pattern
    assert "14 days ago" in told
