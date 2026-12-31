from datetime import date

from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from ..models import Plan, now


async def _find_plan(db: AsyncDatabase, match: dict, **options) -> Plan | None:
    doc = await db.plans.find_one(match, **options)
    return Plan.model_validate(doc) if doc else None


async def get_plan(db: AsyncDatabase, user_id: str, plan_id: str) -> Plan | None:
    return await _find_plan(db, {"_id": plan_id, "userId": user_id})


async def get_plans(db: AsyncDatabase, user_id: str, ids: list[str]) -> dict[str, Plan]:
    """Plans by ID, whatever their status."""
    cursor = db.plans.find({"userId": user_id, "_id": {"$in": ids}})
    return {d["_id"]: Plan.model_validate(d) async for d in cursor}


async def get_active_plan(
    db: AsyncDatabase, user_id: str, week_start: date
) -> Plan | None:
    return await _find_plan(
        db, {"userId": user_id, "weekStart": week_start.isoformat(), "status": "active"}
    )


async def get_active_plans_from(
    db: AsyncDatabase, user_id: str, week_start: date
) -> list[Plan]:
    """The active plans for a week and later ones, in order."""
    cursor = db.plans.find(
        {
            "userId": user_id,
            "status": "active",
            "weekStart": {"$gte": week_start.isoformat()},
        }
    ).sort("weekStart", 1)
    return [Plan.model_validate(d) async for d in cursor]


async def people_with_active_plan(db: AsyncDatabase, week_start: date) -> list[str]:
    """The IDs of everyone with a saved plan for a week."""
    match = {"weekStart": week_start.isoformat(), "status": "active"}
    return [d["userId"] async for d in db.plans.find(match, {"userId": 1})]


async def get_active_plan_with_session(
    db: AsyncDatabase, user_id: str, session_id: str
) -> Plan | None:
    return await _find_plan(
        db, {"userId": user_id, "status": "active", "days.sessions.id": session_id}
    )


async def get_saved_versions(
    db: AsyncDatabase, user_id: str, first: date, last: date
) -> list[Plan]:
    """Every plan the user has saved for the weeks from first to last, including ones
    they replaced since. Oldest first."""
    cursor = db.plans.find(
        {
            "userId": user_id,
            "weekStart": {"$gte": first.isoformat(), "$lte": last.isoformat()},
            "approvedAt": {"$exists": True},
        }
    ).sort([("weekStart", 1), ("version", 1)])
    return [Plan.model_validate(d) async for d in cursor]


async def get_newest_version(
    db: AsyncDatabase, user_id: str, week_start: date
) -> Plan | None:
    """The newest plan for a week, whatever its status."""
    return await _find_plan(
        db,
        {"userId": user_id, "weekStart": week_start.isoformat()},
        sort=[("version", -1)],
    )


async def add_draft(db: AsyncDatabase, draft: Plan) -> None:
    """Saves a draft in place of earlier drafts for the same week."""
    await db.plans.insert_one(draft.to_db())
    await db.plans.update_many(
        {
            "userId": draft.user_id,
            "weekStart": draft.week_start.isoformat(),
            "status": "draft",
            "version": {"$lt": draft.version},
        },
        {"$set": {"status": "replaced"}},
    )


async def activate(db: AsyncDatabase, draft: Plan) -> Plan | None:
    """Puts a draft in place of its week's active plan. Both change, or neither.
    Returns None if it is no longer a draft."""
    async with db.client.start_session() as session:
        async with await session.start_transaction():
            await db.plans.update_many(
                {
                    "userId": draft.user_id,
                    "weekStart": draft.week_start.isoformat(),
                    "status": "active",
                },
                {"$set": {"status": "replaced"}},
                session=session,
            )
            doc = await db.plans.find_one_and_update(
                {"_id": draft.id, "userId": draft.user_id, "status": "draft"},
                {"$set": {"status": "active", "approvedAt": now()}},
                return_document=ReturnDocument.AFTER,
                session=session,
            )
            if not doc:  # changed since it was read, so undo the first step too
                await session.abort_transaction()
    return Plan.model_validate(doc) if doc else None
