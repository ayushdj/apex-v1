from typing import Literal

from pymongo.asynchronous.database import AsyncDatabase

from ..models import ActiveCount


async def set_active_count(db: AsyncDatabase, count: ActiveCount) -> None:
    """Saves how many people were active, in place of an earlier count of the same days."""
    await db.activeCounts.replace_one({"_id": count.id}, count.to_db(), upsert=True)


async def recent_active_counts(
    db: AsyncDatabase, period: Literal["day", "week"], limit: int
) -> list[ActiveCount]:
    """Newest first."""
    cursor = db.activeCounts.find({"period": period}).sort("start", -1).limit(limit)
    return [ActiveCount.model_validate(d) async for d in cursor]
