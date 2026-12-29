"""The signed-in person's account and privacy choices."""

from fastapi import APIRouter, HTTPException

from .. import database
from ..config import contact_email
from ..models.common import Model
from .answering import one_at_a_time
from .dependencies import SIGN_IN, Db, UserId

router = APIRouter()


class Me(Model):
    name: str
    email: str
    ai_consent: bool  # their messages and details may go to the AI service
    contact_email: str  # where to write to whoever runs Apex


@router.get("/me")
async def me(db: Db, user_id: UserId) -> Me:
    """Who is signed in."""
    user = await database.get_user(db, user_id)
    if not user:
        raise HTTPException(401, SIGN_IN)
    return Me(
        name=user.name,
        email=user.email,
        ai_consent=user.ai_consent_at is not None,
        contact_email=contact_email(),
    )


@router.delete("/me", status_code=204)
async def delete_account(db: Db, user_id: UserId) -> None:
    """Deletes the account and everything stored about the person. It can't be undone."""
    # An answer that lands later would leave data behind.
    async with one_at_a_time(db, user_id):
        await database.delete_account(db, user_id)


@router.put("/me/ai-consent", status_code=204)
async def allow_ai(db: Db, user_id: UserId) -> None:
    """Lets the coach send the person's messages and details to the AI service."""
    await database.set_ai_consent(db, user_id, True)


@router.delete("/me/ai-consent", status_code=204)
async def stop_ai(db: Db, user_id: UserId) -> None:
    """Takes that permission back. Chatting stops, and saved plans still work."""
    await database.set_ai_consent(db, user_id, False)
