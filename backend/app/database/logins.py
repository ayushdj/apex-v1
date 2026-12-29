"""Who is signed in. A login lasts until it expires or the user signs out."""

import secrets
from datetime import timedelta
from hashlib import sha256

from pymongo.asynchronous.database import AsyncDatabase

from ..models import Login, now


def _hash(token: str) -> str:
    return sha256(token.encode()).hexdigest()


async def create_login(db: AsyncDatabase, user_id: str, days: int) -> str:
    """Returns the token the device sends with every request. It can't be read back."""
    token = secrets.token_urlsafe(32)
    login = Login(id=_hash(token), user_id=user_id, expires_at=now() + timedelta(days=days))
    await db.logins.insert_one(login.to_db())
    return token


async def get_login(db: AsyncDatabase, token: str) -> Login | None:
    # MongoDB removes expired logins too, but up to a minute or so late.
    doc = await db.logins.find_one({"_id": _hash(token), "expiresAt": {"$gt": now()}})
    return Login.model_validate(doc) if doc else None


async def delete_login(db: AsyncDatabase, token: str) -> None:
    await db.logins.delete_one({"_id": _hash(token)})
