"""/me: the signed-in person's account and privacy choices."""

from fastapi import APIRouter

from ..config import contact_email
from ..models.common import Model
from ..services import me as service
from .dependencies import Db, UserId

router = APIRouter()


class Me(Model):
    name: str
    email: str
    ai_consent: bool  # their messages and details may go to the AI service
    weekly_plans: bool  # the coach drafts their next week every Sunday
    contact_email: str  # where to write to whoever runs Apex


@router.get("/me")
async def me(db: Db, user_id: UserId) -> Me:
    """Who is signed in."""
    user = await service.get_me(db, user_id)
    return Me(
        name=user.name,
        email=user.email,
        ai_consent=user.ai_consent_at is not None,
        weekly_plans=user.weekly_plans,
        contact_email=contact_email(),
    )


@router.delete("/me", status_code=204)
async def delete_account(db: Db, user_id: UserId) -> None:
    """Deletes the account and everything stored about the person. It can't be undone."""
    await service.delete_account(db, user_id)


@router.put("/me/ai-consent", status_code=204)
async def allow_ai(db: Db, user_id: UserId) -> None:
    """Lets the coach send the person's messages and details to the AI service."""
    await service.set_ai_consent(db, user_id, True)


@router.delete("/me/ai-consent", status_code=204)
async def stop_ai(db: Db, user_id: UserId) -> None:
    """Takes that permission back. Chatting stops, and saved plans still work."""
    await service.set_ai_consent(db, user_id, False)


@router.put("/me/weekly-plans", status_code=204)
async def start_weekly_plans(db: Db, user_id: UserId) -> None:
    """Has the coach draft the person's next week every Sunday, if AI coaching is on."""
    await service.set_weekly_plans(db, user_id, True)


@router.delete("/me/weekly-plans", status_code=204)
async def stop_weekly_plans(db: Db, user_id: UserId) -> None:
    """Stops those drafts. Asking for a plan in the chat still works."""
    await service.set_weekly_plans(db, user_id, False)
