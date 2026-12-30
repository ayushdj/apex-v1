import asyncio
from datetime import date

import pytest
from pymongo.errors import DuplicateKeyError

from app import repositories
from app.models import Plan, ProfileFields, WeekPlan
from app.services import checks, messages, plans
from app.services.errors import NotAllowed
from tests.sample import week

MONDAY, SUNDAY = date(2026, 12, 28), date(2027, 1, 3)
ME, OTHER = "user_1", "user_2"


async def propose(db, user=ME, **changes):
    return await plans.propose_plan(db, user, WeekPlan.model_validate(week(**changes)))


async def show(db, plan, user=ME):
    await messages.add_message(db, user, "assistant", "Shall I save this?", plan.id)


async def approve(db, plan, user=ME):
    await show(db, plan, user)
    await messages.add_message(db, user, "user", "yes")
    return await plans.save_plan(db, user, plan.id)


# users and profiles


async def test_same_google_id_gives_the_same_account(db):
    users = await asyncio.gather(
        *(repositories.get_or_create_google_user(db, "g1", "a@example.com", "A") for _ in range(5))
    )
    assert len({u.id for u in users}) == 1
    other = await repositories.get_or_create_google_user(db, "g2", "b@example.com", "B")
    assert other.id != users[0].id


async def test_profile_update_changes_only_what_was_given(db):
    await repositories.update_profile(
        db, ME, ProfileFields(diet="vegetarian", goals=["strength"])
    )
    profile = await repositories.update_profile(db, ME, ProfileFields(goals=["stamina"]))
    assert (profile.diet, profile.goals) == ("vegetarian", ["stamina"])
    assert await db.profiles.count_documents({}) == 1
    assert await repositories.get_profile(db, OTHER) is None


# messages


async def test_recent_messages_are_the_latest_in_order(db):
    for i in range(5):
        await messages.add_message(db, ME, "user", f"message {i}")
    await messages.add_message(db, OTHER, "user", "private")
    texts = [m.text for m in await repositories.recent_messages(db, ME, 3)]
    assert texts == ["message 2", "message 3", "message 4"]


# approving plans


async def test_plan_is_saved_after_the_user_replies(db):
    draft = await propose(db)
    assert await repositories.get_active_plan(db, ME, MONDAY) is None
    saved = await approve(db, draft)
    assert saved.status == "active" and saved.approved_at
    assert await repositories.get_active_plan(db, ME, MONDAY) == saved


async def test_cannot_save_a_draft_the_user_has_not_seen(db):
    draft = await propose(db)
    await messages.add_message(db, ME, "user", "yes")
    with pytest.raises(NotAllowed, match="shown"):
        await plans.save_plan(db, ME, draft.id)


async def test_cannot_save_before_the_user_replies(db):
    draft = await propose(db)
    await messages.add_message(db, ME, "user", "plan my week")
    await show(db, draft)
    with pytest.raises(NotAllowed, match="replied"):
        await plans.save_plan(db, ME, draft.id)


async def test_only_the_newest_draft_can_be_saved(db):
    first = await propose(db)
    await show(db, first)
    second = await propose(db, summary="Lighter")
    await messages.add_message(db, ME, "user", "yes")
    for draft in (first, second):  # replaced, and not shown yet
        with pytest.raises(NotAllowed):
            await plans.save_plan(db, ME, draft.id)
    assert (await approve(db, second)).version == 2


async def test_saving_a_new_version_replaces_the_active_plan(db):
    first = await approve(db, await propose(db))
    second = await approve(db, await propose(db, summary="Lighter"))
    assert second.replaces_plan_id == first.id
    assert (await repositories.get_active_plan(db, ME, MONDAY)).id == second.id
    old = Plan.model_validate(await db.plans.find_one({"_id": first.id}))
    assert old.status == "replaced"


async def test_a_new_draft_leaves_the_active_plan_alone(db):
    active = await approve(db, await propose(db))
    await propose(db, summary="Lighter")
    assert (await repositories.get_active_plan(db, ME, MONDAY)).id == active.id


async def test_database_refuses_two_active_plans_for_a_week(db):
    active = await approve(db, await propose(db))
    copy = active.model_copy(update={"id": "copy", "version": 99})
    with pytest.raises(DuplicateKeyError):
        await db.plans.insert_one(copy.to_db())


# check marks


async def test_check_off_twice_counts_once_and_can_be_undone(db):
    plan = await approve(db, await propose(db))
    session = plan.days[0].sessions[0]
    target = (session.id, session.exercises[0].id)
    first = await checks.check_off(db, ME, *target)
    assert (await checks.check_off(db, ME, *target)).id == first.id
    assert len(await repositories.get_logs(db, ME, MONDAY, SUNDAY)) == 1
    await checks.uncheck(db, ME, *target)
    assert await repositories.get_logs(db, ME, MONDAY, SUNDAY) == []


async def test_dance_gets_one_check_for_the_session(db):
    plan = await approve(db, await propose(db))
    dance = plan.days[1].sessions[0]
    first = await checks.check_off(db, ME, dance.id)
    assert first.date == date(2026, 12, 29) and first.exercise_id is None
    assert (await checks.check_off(db, ME, dance.id)).id == first.id
    await checks.uncheck(db, ME, dance.id)
    assert await repositories.get_logs(db, ME, MONDAY, SUNDAY) == []


async def test_strength_needs_a_real_exercise(db):
    plan = await approve(db, await propose(db))
    for exercise_id in (None, "made-up"):
        with pytest.raises(NotAllowed):
            await checks.check_off(db, ME, plan.days[0].sessions[0].id, exercise_id)


async def test_check_marks_still_match_after_the_plan_changes(db):
    first = await approve(db, await propose(db))
    session = first.days[0].sessions[0]
    log = await checks.check_off(db, ME, session.id, session.exercises[0].id)
    second = await approve(db, await propose(db, squat_weight=45))
    squat = second.days[0].sessions[0].exercises[0]
    assert squat.weight.value == 45
    assert squat.id == log.exercise_id
    assert len(await repositories.get_logs(db, ME, MONDAY, SUNDAY)) == 1


# privacy


async def test_users_cannot_reach_each_others_data(db):
    plan = await approve(db, await propose(db))
    session = plan.days[0].sessions[0]
    target = (session.id, session.exercises[0].id)
    await checks.check_off(db, ME, *target)

    assert await repositories.get_active_plan(db, OTHER, MONDAY) is None
    assert await repositories.get_logs(db, OTHER, MONDAY, SUNDAY) == []
    with pytest.raises(NotAllowed):
        await plans.save_plan(db, OTHER, plan.id)
    with pytest.raises(NotAllowed):
        await messages.add_message(db, OTHER, "assistant", "Yours?", plan.id)
    with pytest.raises(NotAllowed):
        await checks.check_off(db, OTHER, *target)
    await checks.uncheck(db, OTHER, *target)
    assert len(await repositories.get_logs(db, ME, MONDAY, SUNDAY)) == 1
    assert await repositories.get_plans(db, OTHER, [plan.id]) == {}
    [first, *_] = await repositories.recent_messages(db, ME, 10)
    await repositories.delete_message(db, OTHER, first.id)
    assert (await repositories.recent_messages(db, ME, 10))[0].id == first.id


async def test_someone_elses_reply_does_not_approve_my_draft(db):
    plan = await propose(db)
    await show(db, plan)
    await messages.add_message(db, OTHER, "user", "yes")
    with pytest.raises(NotAllowed):
        await plans.save_plan(db, ME, plan.id)
