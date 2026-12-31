"""Database connection, and the rules MongoDB enforces itself."""

from pymongo import ASCENDING, DESCENDING, AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from ..config import setting


def connect() -> AsyncDatabase:
    client = AsyncMongoClient(setting("MONGODB_URI"), tz_aware=True)
    return client[setting("MONGODB_DB")]


async def ensure_indexes(db: AsyncDatabase) -> None:
    """Safe to run every time the server starts."""
    # One account per Google ID.
    await db.users.create_index(
        [("signIns.provider", ASCENDING), ("signIns.providerId", ASCENDING)],
        unique=True,
    )
    # Expired logins are deleted.
    await db.logins.create_index("expiresAt", expireAfterSeconds=0)
    # So are claims left behind by a server that crashed while answering.
    await db.answering.create_index("until", expireAfterSeconds=0)
    # One profile per user.
    await db.profiles.create_index("userId", unique=True)
    # One active plan per user per week.
    await db.plans.create_index(
        [("userId", ASCENDING), ("weekStart", ASCENDING)],
        name="one_active_plan_per_week",
        unique=True,
        partialFilterExpression={"status": "active"},
    )
    # Version numbers don't repeat within a week.
    await db.plans.create_index(
        [("userId", ASCENDING), ("weekStart", ASCENDING), ("version", DESCENDING)],
        unique=True,
    )
    # One check mark per exercise, or per session when it has no exercises.
    await db.logs.create_index(
        [("userId", ASCENDING), ("sessionId", ASCENDING), ("exerciseId", ASCENDING)],
        unique=True,
    )
    # One report per answer.
    await db.reports.create_index(
        [("userId", ASCENDING), ("messageId", ASCENDING)], unique=True
    )
    # Fast lookups.
    await db.plans.create_index([("weekStart", ASCENDING), ("status", ASCENDING)])
    await db.logs.create_index([("userId", ASCENDING), ("date", ASCENDING)])
    await db.messages.create_index([("userId", ASCENDING), ("createdAt", DESCENDING)])
