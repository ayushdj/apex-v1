from datetime import date

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from ..models import Log, Plan
from .errors import NotAllowed


async def check_off(
    db: AsyncDatabase, user_id: str, session_id: str, exercise_id: str | None = None
) -> Log:
    """Marks an exercise done, or a whole session if it has no exercises.
    Doing it twice changes nothing."""
    doc = await db.plans.find_one(
        {"userId": user_id, "status": "active", "days.sessions.id": session_id}
    )
    if not doc:
        raise NotAllowed("That session isn't in your current plan.")
    plan = Plan.model_validate(doc)
    day, session = next(
        (d, s) for d in plan.days for s in d.sessions if s.id == session_id
    )
    if session.exercises and exercise_id not in [e.id for e in session.exercises]:
        raise NotAllowed("Choose one of the exercises in that session.")
    if not session.exercises and exercise_id:
        raise NotAllowed("That session has no exercises to check off.")

    log = Log(
        user_id=user_id,
        plan_id=plan.id,
        date=day.date,
        session_id=session_id,
        exercise_id=exercise_id,
    )
    try:
        await db.logs.insert_one(log.to_db())
        return log
    except DuplicateKeyError:
        return Log.model_validate(
            await db.logs.find_one(
                {
                    "userId": user_id,
                    "sessionId": session_id,
                    "exerciseId": exercise_id,
                }
            )
        )


async def uncheck(
    db: AsyncDatabase, user_id: str, session_id: str, exercise_id: str | None = None
) -> None:
    await db.logs.delete_one(
        {"userId": user_id, "sessionId": session_id, "exerciseId": exercise_id}
    )


async def get_logs(
    db: AsyncDatabase, user_id: str, start: date, end: date
) -> list[Log]:
    """Check marks from start to end, including both days."""
    cursor = db.logs.find(
        {
            "userId": user_id,
            "date": {"$gte": start.isoformat(), "$lte": end.isoformat()},
        }
    ).sort("completedAt", 1)
    return [Log.model_validate(d) async for d in cursor]
