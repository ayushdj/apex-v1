"""Weekly plans: drafting them, saving them once approved, and showing them."""

from datetime import date, timedelta

from pymongo.asynchronous.database import AsyncDatabase

from .. import repositories
from ..models import Log, Plan, WeekPlan
from .errors import NotAllowed


async def get_recent_weeks(
    db: AsyncDatabase, user_id: str, today: date
) -> list[tuple[Plan, list[Log]]]:
    """The saved plans for last week and later ones, in order, with their check marks.
    Last week is there so that its last days can still be ticked."""
    last_monday = today - timedelta(days=today.weekday() + 7)
    return [
        (
            plan,
            await repositories.get_logs(db, user_id, plan.days[0].date, plan.days[-1].date),
        )
        for plan in await repositories.get_active_plans_from(db, user_id, last_monday)
    ]


async def get_shown_draft(db: AsyncDatabase, user_id: str) -> Plan | None:
    """The last plan the user was shown, if it is still waiting for approval."""
    shown = await repositories.last_message_with_draft(db, user_id)
    plan = await repositories.get_plan(db, user_id, shown.plan_id) if shown else None
    return plan if plan and plan.status == "draft" else None


def _keep_ids(week: WeekPlan, previous: Plan) -> None:
    """Reuses IDs for sessions and exercises that carry over from the previous
    version, so their check marks still match."""
    for day, old_day in zip(week.days, previous.days):
        old_sessions = {(s.type, s.title): s for s in old_day.sessions}
        for session in day.sessions:
            old = old_sessions.pop((session.type, session.title), None)
            if not old:
                continue
            session.id = old.id
            old_ids = {e.name: e.id for e in old.exercises}
            for exercise in session.exercises:
                exercise.id = old_ids.pop(exercise.name, exercise.id)


async def propose_plan(db: AsyncDatabase, user_id: str, week: WeekPlan) -> Plan:
    """Saves a new draft. Earlier drafts for the same week can no longer be approved."""
    previous = await repositories.get_newest_version(db, user_id, week.week_start)
    week = week.model_copy(deep=True)
    if previous:
        _keep_ids(week, previous)
    draft = Plan(
        **week.model_dump(),
        user_id=user_id,
        version=previous.version + 1 if previous else 1,
        replaces_plan_id=previous.id if previous else None,
    )
    await repositories.add_draft(db, draft)
    return draft


async def save_plan(db: AsyncDatabase, user_id: str, plan_id: str) -> Plan:
    """Makes a draft the active plan for its week.

    Refuses unless it is the last plan the user was shown and they have replied
    since. Whether that reply means "yes" is for the agent to judge.
    """
    replaced = "That draft has been replaced by a newer one."
    plan = await repositories.get_plan(db, user_id, plan_id)
    if not plan:
        raise NotAllowed("That plan doesn't exist.")
    if plan.status == "active":
        return plan
    if plan.status != "draft":
        raise NotAllowed(replaced)

    shown = await repositories.last_message_with_draft(db, user_id)
    if not shown or shown.plan_id != plan_id:
        raise NotAllowed("The user hasn't been shown this draft yet.")
    if not await repositories.has_written_since(db, user_id, shown.created_at):
        raise NotAllowed("The user hasn't replied to this draft yet.")

    saved = await repositories.activate(db, plan)
    if not saved:
        raise NotAllowed(replaced)
    return saved
