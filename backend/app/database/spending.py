"""What the AI has cost each month. It isn't linked to anyone."""

from pymongo.asynchronous.database import AsyncDatabase

from ..models import now


def _month() -> str:
    return f"{now():%Y-%m}"


async def add_spending(db: AsyncDatabase, dollars: float) -> None:
    await db.spending.update_one(
        {"_id": _month()}, {"$inc": {"dollars": dollars, "calls": 1}}, upsert=True
    )


async def spent_this_month(db: AsyncDatabase) -> float:
    doc = await db.spending.find_one({"_id": _month()})
    return doc["dollars"] if doc else 0
