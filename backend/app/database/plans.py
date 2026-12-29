from datetime import date, timedelta

from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from ..models import Plan, WeekPlan, now
from .errors import NotAllowed
from .messages import last_message_with_draft


async def get_active_plan(
    db: AsyncDatabase, user_id: str, week_start: date
) -> Plan | None:
    doc = await db.plans.find_one(
        {"userId": user_id, "weekStart": week_start.isoformat(), "status": "active"}
    )
    return Plan.model_validate(doc) if doc else None


async def get_current_plans(db: AsyncDatabase, user_id: str, today: date) -> list[Plan]:
    """The active plans for this week and later ones, in order."""
    monday = today - timedelta(days=today.weekday())
    cursor = db.plans.find(
        {"userId": user_id, "status": "active", "weekStart": {"$gte": monday.isoformat()}}
    ).sort("weekStart", 1)
    return [Plan.model_validate(d) async for d in cursor]


async def get_plans(db: AsyncDatabase, user_id: str, ids: list[str]) -> dict[str, Plan]:
    """Plans by ID, whatever their status."""
    cursor = db.plans.find({"userId": user_id, "_id": {"$in": ids}})
    return {d["_id"]: Plan.model_validate(d) async for d in cursor}


async def get_shown_draft(db: AsyncDatabase, user_id: str) -> Plan | None:
    """The last plan the user was shown, if it is still waiting for approval."""
    shown = await last_message_with_draft(db, user_id)
    if not shown:
        return None
    doc = await db.plans.find_one(
        {"_id": shown["planId"], "userId": user_id, "status": "draft"}
    )
    return Plan.model_validate(doc) if doc else None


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
    same_week = {"userId": user_id, "weekStart": week.week_start.isoformat()}
    latest = await db.plans.find_one(same_week, sort=[("version", -1)])
    previous = Plan.model_validate(latest) if latest else None
    week = week.model_copy(deep=True)
    if previous:
        _keep_ids(week, previous)
    plan = Plan(
        **week.model_dump(),
        user_id=user_id,
        version=previous.version + 1 if previous else 1,
        replaces_plan_id=previous.id if previous else None,
    )
    await db.plans.insert_one(plan.to_db())
    await db.plans.update_many(
        {**same_week, "status": "draft", "version": {"$lt": plan.version}},
        {"$set": {"status": "replaced"}},
    )
    return plan


async def save_plan(db: AsyncDatabase, user_id: str, plan_id: str) -> Plan:
    """Makes a draft the active plan for its week.

    Refuses unless it is the last plan the user was shown and they have replied
    since. Whether that reply means "yes" is for the agent to judge.
    """
    doc = await db.plans.find_one({"_id": plan_id, "userId": user_id})
    if not doc:
        raise NotAllowed("That plan doesn't exist.")
    if doc["status"] == "active":
        return Plan.model_validate(doc)
    if doc["status"] != "draft":
        raise NotAllowed("That draft has been replaced by a newer one.")

    shown = await last_message_with_draft(db, user_id)
    if not shown or shown["planId"] != plan_id:
        raise NotAllowed("The user hasn't been shown this draft yet.")
    replied = await db.messages.find_one(
        {"userId": user_id, "role": "user", "createdAt": {"$gt": shown["createdAt"]}}
    )
    if not replied:
        raise NotAllowed("The user hasn't replied to this draft yet.")

    async def activate(session):
        # Both changes happen together, or neither does.
        await db.plans.update_many(
            {"userId": user_id, "weekStart": doc["weekStart"], "status": "active"},
            {"$set": {"status": "replaced"}},
            session=session,
        )
        return await db.plans.find_one_and_update(
            {"_id": plan_id, "userId": user_id, "status": "draft"},
            {"$set": {"status": "active", "approvedAt": now()}},
            return_document=ReturnDocument.AFTER,
            session=session,
        )

    async with db.client.start_session() as session:
        async with await session.start_transaction():
            saved = await activate(session)
            if not saved:  # changed since we read it; undo the first step too
                raise NotAllowed("That draft has been replaced by a newer one.")
    return Plan.model_validate(saved)
