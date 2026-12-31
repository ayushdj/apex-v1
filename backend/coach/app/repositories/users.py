from datetime import date, datetime

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from ..models import SignIn, User, now

# Everything that belongs to a person, by its `userId`. Add new collections here.
OWNED = ("logins", "profiles", "plans", "messages", "logs", "reports")


async def get_or_create_google_user(
    db: AsyncDatabase, google_id: str, email: str, name: str
) -> User:
    """Finds the account for a Google ID that has already been verified, or creates it."""
    match = {
        "signIns": {"$elemMatch": {"provider": "google", "providerId": google_id}}
    }
    if doc := await db.users.find_one(match):
        return User.model_validate(doc)
    user = User(
        name=name,
        email=email,
        sign_ins=[SignIn(provider="google", provider_id=google_id)],
    )
    try:
        await db.users.insert_one(user.to_db())
        return user
    except DuplicateKeyError:  # another request created it a moment ago
        return User.model_validate(await db.users.find_one(match))


async def get_user(db: AsyncDatabase, user_id: str) -> User | None:
    doc = await db.users.find_one({"_id": user_id})
    return User.model_validate(doc) if doc else None


async def set_ai_consent(db: AsyncDatabase, user_id: str, allowed: bool) -> None:
    """Records whether their messages and details may go to the AI service."""
    change = {"$set": {"aiConsentAt": now()}} if allowed else {"$unset": {"aiConsentAt": ""}}
    await db.users.update_one({"_id": user_id}, change)


async def set_weekly_plans(db: AsyncDatabase, user_id: str, wanted: bool) -> None:
    await db.users.update_one({"_id": user_id}, {"$set": {"weeklyPlans": wanted}})


async def start_weekly_try(db: AsyncDatabase, user_id: str, week: date, limit: int) -> bool:
    """Counts one more try at drafting their next week. False if there were enough."""
    day = week.isoformat()
    same = {"$eq": ["$weeklyTries.week", day]}
    changed = await db.users.update_one(
        {
            "_id": user_id,
            "$or": [{"weeklyTries.week": {"$ne": day}}, {"weeklyTries.count": {"$lt": limit}}],
        },
        [
            {
                "$set": {
                    "weeklyTries": {
                        "week": day,
                        "count": {"$cond": [same, {"$add": ["$weeklyTries.count", 1]}, 1]},
                    }
                }
            }
        ],
    )
    return changed.modified_count == 1


async def set_last_active(
    db: AsyncDatabase, user_id: str, time: datetime, day: datetime, unless_since: datetime
) -> None:
    """Records that they used the app at a time, unless they did so recently.
    `day` is when that day started. The last time before it is kept too."""
    earlier = {"$lt": ["$lastActiveAt", day]}
    await db.users.update_one(
        {"_id": user_id, "lastActiveAt": {"$not": {"$gte": unless_since}}},
        [
            {
                "$set": {
                    "activeBefore": {"$cond": [earlier, "$lastActiveAt", "$activeBefore"]},
                    "lastActiveAt": time,
                }
            }
        ],
    )


async def count_active(db: AsyncDatabase, start: datetime, today: datetime) -> int:
    """How many people used the app from `start` until today began. People who have
    already been back today are counted by the last time before."""
    return await db.users.count_documents(
        {
            "$or": [
                {"lastActiveAt": {"$gte": start, "$lt": today}},
                {"lastActiveAt": {"$gte": today}, "activeBefore": {"$gte": start}},
            ]
        }
    )


async def delete_account(db: AsyncDatabase, user_id: str) -> None:
    """Deletes the person and everything stored about them, or nothing if it fails."""
    async with db.client.start_session() as session:
        async with await session.start_transaction():
            for name in OWNED:
                await db[name].delete_many({"userId": user_id}, session=session)
            await db.users.delete_one({"_id": user_id}, session=session)
