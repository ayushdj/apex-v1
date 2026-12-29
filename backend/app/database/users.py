from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from ..models import SignIn, User


async def sign_in_with_google(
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
