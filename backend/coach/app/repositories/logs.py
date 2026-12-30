from datetime import date

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from ..models import Log


async def add_log(db: AsyncDatabase, log: Log) -> Log:
    """Saves a check mark, or returns the one that is already there."""
    try:
        await db.logs.insert_one(log.to_db())
        return log
    except DuplicateKeyError:
        return Log.model_validate(
            await db.logs.find_one(
                {
                    "userId": log.user_id,
                    "sessionId": log.session_id,
                    "exerciseId": log.exercise_id,
                }
            )
        )


async def delete_log(
    db: AsyncDatabase, user_id: str, session_id: str, exercise_id: str | None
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
