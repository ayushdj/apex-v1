"""Drafting next week without being asked, with a scripted stand-in for the model."""

import asyncio
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest

from app import repositories
from app.agents.llm import ModelError
from app.models import ProfileFields, WeekPlan, common
from app.services import messages, plans, weekly
from app.services.answering import one_at_a_time
from app.services.weekly import Result, draft_weekly_plans
from tests.sample import as_draft, week
from tests.scripted_model import Script, ask_tool, say
from tests.services.test_progress import save, tick

MONDAY = date(2026, 12, 28)
SUNDAY = MONDAY + timedelta(days=6)
NEXT = MONDAY + timedelta(days=7)
NEW_YORK = "America/New_York"


@pytest.fixture
def clock(monkeypatch):
    """Sets the time, by default Sunday 5 pm in New York."""

    def set_time(day=SUNDAY, hour=17, zone=NEW_YORK, minute=0):
        local = datetime(day.year, day.month, day.day, hour, minute, tzinfo=ZoneInfo(zone))
        time = local.astimezone(timezone.utc)
        monkeypatch.setattr(common, "now", lambda: time)
        monkeypatch.setattr(weekly, "now", lambda: time)

    set_time()
    return set_time


async def person(db, name="ada", zone=NEW_YORK, plan=True):
    """Someone who allows AI coaching, with a saved plan for this week."""
    user = await repositories.get_or_create_google_user(db, name, f"{name}@example.com", name)
    await repositories.set_ai_consent(db, user.id, True)
    await repositories.update_profile(db, user.id, ProfileFields(goals=[f"{name}'s goal"]))
    await repositories.set_timezone(db, user.id, zone)
    if plan:
        saved = await save(db, week(start=MONDAY), user=user.id)
        await tick(db, saved, "Goblet squat", user=user.id)
        # They approved it the week before.
        before = datetime(2026, 12, 27, tzinfo=timezone.utc)
        await db.messages.update_many({"userId": user.id}, {"$set": {"createdAt": before}})
    return user.id


def next_week(weight=40, start=NEXT):
    return ask_tool("propose_plan", as_draft(week(start=start, squat_weight=weight)))


def drafts(weight=40):
    return Script(next_week(weight), say("How did it feel?"))


async def always_drafts(sent, *_):
    """Works for several people at once, unlike a script."""
    return say("Done.") if sent[-1]["role"] == "tool" else next_week()


def full_week(start=NEXT):
    return WeekPlan.model_validate(week(start=start))


async def chat(db, user):
    return [(m.role, m.text) for m in await repositories.recent_messages(db, user, 50)]


async def test_a_draft_waits_in_the_chat_and_can_be_approved(db, clock):
    user = await person(db)
    script = drafts()
    assert await draft_weekly_plans(db, script) == Result(drafted=1)
    draft = await plans.get_shown_draft(db, user)
    assert (draft.week_start, draft.status) == (NEXT, "draft")
    assert await repositories.get_active_plan(db, user, NEXT) is None  # not saved by itself
    assert (await chat(db, user))[-1] == ("assistant", "How did it feel?")
    # The job's own words are not in the chat, and it is told not to ask first.
    assert "weekly job" not in str(await chat(db, user))
    sent = script.seen[0][0]
    assert "weekly job" in sent[-1]["content"] and str(NEXT) in sent[-1]["content"]
    assert "Goblet squat 3x8 at 40 lb" in sent[0]["content"] and "STOP" not in sent[0]["content"]

    await messages.add_message(db, user, "user", "Yes, save this plan.")
    assert (await plans.save_plan(db, user, draft.id)).status == "active"


async def test_running_again_changes_nothing(db, clock):
    user = await person(db)
    await draft_weekly_plans(db, drafts())
    before = await chat(db, user)
    clock(hour=18)
    assert await draft_weekly_plans(db, Script()) == Result(skipped=1)
    await messages.add_message(db, user, "user", "No thanks")
    clock(hour=19)
    assert await draft_weekly_plans(db, Script()) == Result(skipped=1)
    assert await chat(db, user) == [*before, ("user", "No thanks")]


async def test_two_runs_at_once_make_one_draft(db, clock):
    user = await person(db)
    results = await asyncio.gather(*(draft_weekly_plans(db, drafts()) for _ in range(3)))
    assert sum(r.drafted for r in results) == 1
    assert len([m for m in await chat(db, user) if m[1] == "How did it feel?"]) == 1


@pytest.mark.parametrize(
    "zone, day, hour, minute, due",
    [
        (NEW_YORK, SUNDAY, 15, 59, False),
        (NEW_YORK, SUNDAY, 16, 0, True),
        (NEW_YORK, SUNDAY, 23, 59, True),
        (NEW_YORK, NEXT, 0, 0, False),
        (NEW_YORK, SUNDAY - timedelta(days=1), 18, 0, False),
        ("Pacific/Kiritimati", SUNDAY, 16, 0, True),  # the first place, UTC+14
        ("Pacific/Pago_Pago", SUNDAY, 23, 59, True),  # nearly the last, UTC-11
        ("Asia/Kolkata", SUNDAY, 16, 0, True),  # half an hour off
        ("Asia/Kathmandu", SUNDAY, 23, 59, True),  # 45 minutes off
    ],
)
async def test_it_is_time_from_4_pm_on_sunday_where_they_are(db, clock, zone, day, hour, minute, due):
    await person(db, zone=zone)
    clock(day, hour, zone, minute)
    assert (await draft_weekly_plans(db, drafts())).drafted == due


async def test_each_person_gets_it_in_their_own_time_zone(db, clock):
    tokyo, new_york = await person(db, "tokyo", "Asia/Tokyo"), await person(db, "new york")
    clock(SUNDAY, 17, "Asia/Tokyo")  # 3 am in New York
    assert await draft_weekly_plans(db, drafts()) == Result(drafted=1, skipped=1)
    assert await plans.get_shown_draft(db, tokyo)
    clock(SUNDAY, 17, NEW_YORK)  # Monday morning in Tokyo
    script = drafts()
    assert await draft_weekly_plans(db, script) == Result(drafted=1, skipped=1)
    assert await plans.get_shown_draft(db, new_york)
    told = script.seen[0][0][0]["content"]
    assert "new york's goal" in told and "tokyo's goal" not in told


async def test_who_does_not_get_one(db, clock):
    no_consent, switched_off, planned = [await person(db, n) for n in ("a", "b", "c")]
    await person(db, "no plan this week", plan=False)
    await repositories.set_ai_consent(db, no_consent, False)
    await repositories.set_weekly_plans(db, switched_off, False)
    await save(db, week(start=NEXT), user=planned)
    assert await draft_weekly_plans(db, Script()) == Result(skipped=3)


async def test_a_draft_they_made_in_the_chat_is_left_alone(db, clock):
    user = await person(db)
    mine = await plans.propose_plan(db, user, full_week())
    await messages.add_message(db, user, "assistant", "Save it?", mine.id)
    assert await draft_weekly_plans(db, Script()) == Result(skipped=1)
    assert (await plans.get_shown_draft(db, user)).id == mine.id


async def test_a_draft_that_was_never_shown_is_made_again(db, clock):
    user = await person(db)
    await plans.propose_plan(db, user, full_week())  # then the job was stopped
    assert await draft_weekly_plans(db, drafts()) == Result(drafted=1)
    assert (await plans.get_shown_draft(db, user)).version == 2


async def test_someone_who_is_chatting_is_left_for_the_next_run(db, clock):
    user = await person(db)
    async with one_at_a_time(db, user):
        assert await draft_weekly_plans(db, Script()) == Result(skipped=1)
    assert await draft_weekly_plans(db, drafts()) == Result(drafted=1)


async def test_the_job_can_only_draft_next_week(db, clock):
    user = await person(db)
    waiting = await plans.propose_plan(db, user, full_week())
    # A draft for a later week that they were shown, and wrote after.
    shown = await plans.propose_plan(db, user, full_week(NEXT + timedelta(days=7)))
    await messages.add_message(db, user, "assistant", "Save it?", shown.id)
    await messages.add_message(db, user, "user", "Hm")
    script = Script(
        ask_tool("save_plan"),
        ask_tool("update_profile", {"goals": ["made up"]}),
        next_week(start=MONDAY),
        next_week(),
        say("Here it is."),
    )
    assert await draft_weekly_plans(db, script) == Result(drafted=1)
    assert all("error" in script.result(i) for i in (1, 2, 3))
    assert (await repositories.get_plan(db, user, shown.id)).status == "draft"
    assert (await repositories.get_profile(db, user)).goals == ["ada's goal"]
    assert (await repositories.get_plan(db, user, waiting.id)).status == "replaced"


async def test_weights_go_up_only_if_they_wrote_this_week(db, clock):
    user = await person(db)
    script = Script(next_week(45), next_week(40), say("Same weights. How did it feel?"))
    assert await draft_weekly_plans(db, script) == Result(drafted=1)
    assert "haven't said how this week felt" in script.result(1)["problems"][0]

    other = await person(db, "bob")
    await messages.add_message(db, other, "user", "Squats felt easy")
    said = datetime(2026, 12, 30, tzinfo=timezone.utc)
    await db.messages.update_one({"userId": other, "text": "Squats felt easy"}, {"$set": {"createdAt": said}})
    assert await draft_weekly_plans(db, drafts(weight=45)) == Result(drafted=1, skipped=1)
    [squat, _] = (await plans.get_shown_draft(db, other)).days[0].sessions[0].exercises
    assert squat.weight.value == 45
    assert user != other


async def test_a_failure_is_tried_again_but_not_forever(db, clock):
    user = await person(db)
    before = await chat(db, user)

    async def broken(*_):
        raise ModelError("down")

    assert await draft_weekly_plans(db, broken) == Result(failed=1)
    # Talking without drafting is a failure too, and isn't shown to the person.
    assert await draft_weekly_plans(db, Script(say("How are you?"))) == Result(failed=1)
    assert await draft_weekly_plans(db, broken) == Result(failed=1)
    assert await draft_weekly_plans(db, Script()) == Result(skipped=1)
    assert await chat(db, user) == before
    # The next week starts from zero.
    assert await repositories.start_weekly_try(db, user, NEXT, weekly.MAX_TRIES)


async def test_one_persons_failure_does_not_stop_the_others(db, clock):
    for name in ("ada", "bob", "cyd"):
        await person(db, name)

    async def fails_for_bob(sent, *_):
        if "bob's goal" in sent[0]["content"]:
            raise ValueError("something unexpected")
        return await always_drafts(sent)

    assert await draft_weekly_plans(db, fails_for_bob) == Result(drafted=2, failed=1)


async def test_it_stops_when_the_budget_is_used_up(db, clock):
    for name in ("ada", "bob"):
        await person(db, name)
    await repositories.add_spending(db, 30)
    assert await draft_weekly_plans(db, Script()) == Result(skipped=2)
    await db.spending.delete_many({})  # and the tries weren't used up
    assert await draft_weekly_plans(db, always_drafts) == Result(drafted=2)
