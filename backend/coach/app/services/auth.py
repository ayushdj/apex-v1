"""Signing in and out. A login lasts until it expires or the person signs out."""

import logging
import secrets
from datetime import timedelta
from hashlib import sha256

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

from .. import repositories
from ..config import whole_number
from ..models import Login, User, now
from .errors import SignInFailed, SignInNeeded, Unavailable
from .google import GoogleUnavailable, InvalidGoogleToken, verify_google_token

log = logging.getLogger("uvicorn.error")
ACTIVE_EVERY = timedelta(hours=1)  # how often to save when someone was last active


def _hash(token: str) -> str:
    return sha256(token.encode()).hexdigest()


async def create_login(db: AsyncDatabase, user_id: str, days: int) -> str:
    """Returns the token the device sends with every request. It can't be read back."""
    token = secrets.token_urlsafe(32)
    login = Login(id=_hash(token), user_id=user_id, expires_at=now() + timedelta(days=days))
    await repositories.add_login(db, login)
    return token


async def sign_in_with_google(db: AsyncDatabase, id_token: str) -> tuple[User, str]:
    """Returns the person and their token, creating an account the first time."""
    try:
        account = await verify_google_token(id_token)
    except InvalidGoogleToken as error:
        log.warning("Rejected a Google sign-in: %s", type(error.__cause__ or error).__name__)
        raise SignInFailed("Google sign-in didn't work. Please try again.") from error
    except GoogleUnavailable as error:
        log.error("Google can't be reached: %s", error)
        raise Unavailable("Google can't be reached right now. Please try again.") from error
    user = await repositories.get_or_create_google_user(
        db, account.id, account.email, account.name
    )
    return user, await create_login(db, user.id, whole_number("SIGN_IN_DAYS"))


async def signed_in_user_id(db: AsyncDatabase, token: str) -> str:
    login = await repositories.get_login(db, _hash(token))
    if not login:
        raise SignInNeeded
    try:
        await repositories.set_last_active(db, login.user_id, now() - ACTIVE_EVERY)
    except PyMongoError as error:  # not worth failing their request for
        log.warning("Could not save when someone was last active: %s", error)
    return login.user_id


async def sign_out(db: AsyncDatabase, token: str) -> None:
    await repositories.delete_login(db, _hash(token))
