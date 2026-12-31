"""The signed-in person's account and privacy choices."""

from pymongo.asynchronous.database import AsyncDatabase

from .. import repositories
from ..models import User
from .answering import one_at_a_time
from .errors import SignInNeeded


async def get_me(db: AsyncDatabase, user_id: str) -> User:
    if user := await repositories.get_user(db, user_id):
        return user
    raise SignInNeeded  # the account was deleted


async def set_ai_consent(db: AsyncDatabase, user_id: str, allowed: bool) -> None:
    await repositories.set_ai_consent(db, user_id, allowed)


async def set_weekly_plans(db: AsyncDatabase, user_id: str, wanted: bool) -> None:
    await repositories.set_weekly_plans(db, user_id, wanted)


async def delete_account(db: AsyncDatabase, user_id: str) -> None:
    # An answer that lands later would leave data behind.
    async with one_at_a_time(db, user_id):
        await repositories.delete_account(db, user_id)
