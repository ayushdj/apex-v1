from pymongo.asynchronous.database import AsyncDatabase

from ..models import Login, now


async def add_login(db: AsyncDatabase, login: Login) -> None:
    await db.logins.insert_one(login.to_db())


async def get_login(db: AsyncDatabase, login_id: str) -> Login | None:
    # MongoDB removes expired logins too, but up to a minute or so late.
    doc = await db.logins.find_one({"_id": login_id, "expiresAt": {"$gt": now()}})
    return Login.model_validate(doc) if doc else None


async def delete_login(db: AsyncDatabase, login_id: str) -> None:
    await db.logins.delete_one({"_id": login_id})
