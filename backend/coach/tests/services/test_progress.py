"""What someone did, worked out from their saved plans and check marks."""

from datetime import date, datetime, timedelta, timezone

import pytest

from app import repositories
from app.models import WeekPlan
from app.services import checks, messages, plans
from app.services import progress as service
from app.services.progress import exercise_key, get_progress
from tests.sample import week

ME = "user_1"
MONDAY = date(2026, 12, 28)
LAST = MONDAY - timedelta(weeks=1)


@pytest.fixture
def today(monkeypatch):
    """Sets the date, at noon in New York."""

    def set_today(day):
        class Clock(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(day.year, day.month, day.day, 17, tzinfo=timezone.utc).astimezone(tz)

        monkeypatch.setattr(service, "datetime", Clock)

    set_today(MONDAY)
    return set_today


async def save(db, plan, saved_on=None, user=ME):
    """Saves a week, by default the day before it starts."""
    draft = await plans.propose_plan(db, user, WeekPlan.model_validate(plan))
    await messages.add_message(db, user, "assistant", "Save it?", draft.id)
    await messages.add_message(db, user, "user", "yes")
    saved = await plans.save_plan(db, user, draft.id)
    day = saved_on or saved.week_start - timedelta(days=1)
    time = datetime(day.year, day.month, day.day, 17, tzinfo=timezone.utc)
    await db.plans.update_one({"_id": saved.id}, {"$set": {"approvedAt": time}})
    return saved


async def tick(db, plan, *names, user=ME):
    for day in plan.days:
        for s in day.sessions:
            if s.title in names:
                await checks.check_off(db, user, s.id)
            for e in s.exercises:
                if e.name in names:
                    await checks.check_off(db, user, s.id, e.id)


async def progress(db, user=ME):
    return await get_progress(db, user, "America/New_York")


def outline(review):
    return {
        s.title: (s.finished, [e.name for e in s.done], [e.name for e in s.left])
        for s in review.sessions
    }


def squat(found):
    return found.lifts[exercise_key("Goblet squat")]


async def test_what_was_ticked_and_what_was_left(db, today):
    await tick(db, await save(db, week(start=LAST)), "Goblet squat")
    found = await progress(db)
    assert outline(found.weeks[0]) == {
        "Lower body": (False, ["Goblet squat"], ["Push-up"]),
        "Dance class": (False, [], []),
    }
    assert squat(found).done.weight.value == 40 and squat(found).done_on == LAST
    assert found.lifts[exercise_key("push ups")].done is None
    assert found.last_day == LAST


async def test_today_and_later_days_are_not_missed(db, today):
    plan = await save(db, week(start=MONDAY))
    assert (await progress(db)).weeks[0].sessions == []
    await tick(db, plan, "Goblet squat")  # today, with the push-ups still to do
    assert outline((await progress(db)).weeks[0]) == {"Lower body": (False, ["Goblet squat"], [])}
    today(MONDAY + timedelta(days=1))
    assert outline((await progress(db)).weeks[0]) == {
        "Lower body": (False, ["Goblet squat"], ["Push-up"])
    }


async def test_days_before_the_plan_was_saved_are_not_missed(db, today):
    # Lifting is on Monday and dance on Tuesday.
    plan = await save(db, week(start=LAST), saved_on=LAST)
    assert list(outline((await progress(db)).weeks[0])) == ["Dance class"]
    # Saving a new version later doesn't hide what the first one asked for.
    await save(db, plan.model_dump(include={"week_start", "summary", "days"}), LAST + timedelta(days=4))
    assert list(outline((await progress(db)).weeks[0])) == ["Dance class"]


async def test_a_tick_keeps_the_weight_it_was_made_at(db, today):
    await tick(db, await save(db, week(start=LAST)), "Goblet squat")
    await save(db, week(start=LAST, squat_weight=50))
    found = await progress(db)
    assert outline(found.weeks[0])["Lower body"] == (False, ["Goblet squat"], ["Push-up"])
    assert squat(found).done.weight.value == 40 and squat(found).left is None


async def test_work_later_taken_out_of_the_plan_still_counts(db, today):
    await tick(db, await save(db, week(start=LAST)), "Goblet squat", "Dance class")
    changed = week(start=LAST)
    changed["days"][0]["sessions"][0]["title"] = "Legs"  # so it is a new session
    changed["days"][1]["sessions"] = []
    await save(db, changed)
    found = await progress(db)
    assert outline(found.weeks[0]) == {
        "Legs": (False, [], ["Goblet squat", "Push-up"]),
        "Lower body": (False, ["Goblet squat"], []),  # the rest is no longer asked for
        "Dance class": (True, [], []),
    }
    assert squat(found).done and squat(found).left is None


async def test_a_later_miss_is_shown_beside_the_last_tick(db, today):
    await tick(db, await save(db, week(start=LAST - timedelta(weeks=1))), "Goblet squat")
    await save(db, week(start=LAST, squat_weight=45))
    lift = squat(await progress(db))
    assert (lift.done.weight.value, lift.left.weight.value, lift.left_on) == (40, 45, LAST)


async def test_a_tick_on_a_later_day_counts_as_today(db, today):
    await tick(db, await save(db, week(start=MONDAY)), "Dance class")  # tomorrow's
    found = await progress(db)
    assert outline(found.weeks[0]) == {"Dance class": (True, [], [])}
    assert found.last_day == MONDAY


async def test_only_four_weeks_and_only_your_own(db, today):
    for weeks in (1, 4, 5):
        await tick(db, await save(db, week(start=MONDAY - timedelta(weeks=weeks))), "Goblet squat")
    await tick(db, await save(db, week(start=LAST), user="user_2"), "Dance class", user="user_2")
    found = await progress(db)
    assert [w.week_start for w in found.weeks] == [MONDAY - timedelta(weeks=4), LAST]
    assert found.last_day == LAST
    nobody = await progress(db, "user_3")
    assert (nobody.weeks, nobody.lifts, nobody.last_day) == ([], {}, None)


async def test_drafts_that_were_never_saved_do_not_count(db, today):
    await plans.propose_plan(db, ME, WeekPlan.model_validate(week(start=LAST)))
    assert (await progress(db)).weeks == []
    assert await repositories.get_saved_versions(db, ME, LAST, MONDAY) == []


@pytest.mark.parametrize(
    "a, b, same",
    [
        ("Push-up", "push ups", True),
        ("Bench press, dumbbell", "Dumbbell bench press", True),
        ("Leg press", "Leg presses", False),  # missed, which only means no history
        ("Back squat", "Goblet squat", False),
        ("Barbell squat", "Squat", False),
    ],
)
def test_names_that_mean_the_same_exercise(a, b, same):
    assert (exercise_key(a) == exercise_key(b)) is same
