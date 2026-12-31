"""/plans: saved weeks, with their check marks."""

from datetime import date

from fastapi import APIRouter

from ..models import Plan
from ..models.common import Model
from ..services import plans as service
from .dependencies import Db, UserId

router = APIRouter()


class Check(Model):
    session_id: str
    exercise_id: str | None = None  # empty for sessions without exercises


class PlannedWeek(Model):
    plan: Plan
    checks: list[Check]  # what has been done


@router.get("/plans")
async def plans(today: date, db: Db, user_id: UserId) -> list[PlannedWeek]:
    """The saved plans for the week before `today`'s, that week, and any later ones, in order.

    `today` is the date where the user is, which the server can't know.
    """
    return [
        PlannedWeek(
            plan=plan,
            checks=[Check(session_id=x.session_id, exercise_id=x.exercise_id) for x in logs],
        )
        for plan, logs in await service.get_recent_weeks(db, user_id, today)
    ]
