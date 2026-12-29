from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from ..models import Profile, ProfileFields, now


async def get_profile(db: AsyncDatabase, user_id: str) -> Profile | None:
    doc = await db.profiles.find_one({"userId": user_id})
    return Profile.model_validate(doc) if doc else None


async def update_profile(
    db: AsyncDatabase, user_id: str, changes: ProfileFields
) -> Profile:
    """Changes only the fields that were given. A given list replaces the old one."""
    changed = changes.model_dump(by_alias=True, exclude_unset=True)
    changed["updatedAt"] = now()
    defaults = Profile(user_id=user_id).to_db()
    doc = await db.profiles.find_one_and_update(
        {"userId": user_id},
        {
            "$set": changed,
            "$setOnInsert": {k: v for k, v in defaults.items() if k not in changed},
        },
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return Profile.model_validate(doc)


async def set_timezone(db: AsyncDatabase, user_id: str, timezone: str) -> Profile:
    """Records the device's time zone, creating the profile if there isn't one."""
    new = Profile(user_id=user_id, timezone=timezone).to_db()
    del new["timezone"]
    doc = await db.profiles.find_one_and_update(
        {"userId": user_id},
        {"$set": {"timezone": timezone}, "$setOnInsert": new},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return Profile.model_validate(doc)
