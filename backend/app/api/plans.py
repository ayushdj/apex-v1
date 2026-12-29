"""My Plan: saved weeks, and check marks."""

from datetime import date
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query

from .. import database
from ..database import NotAllowed
from ..models import Plan
from ..models.common import Model
from .dependencies import Db, UserId

router = APIRouter()

Id = Annotated[str, Path(max_length=64)]
ExerciseId = Annotated[
    str | None,
    Query(alias="exerciseId", max_length=64, description="Leave out if the session has none"),
]


class Check(Model):
    session_id: str
    exercise_id: str | None = None  # empty for sessions without exercises


class PlannedWeek(Model):
    plan: Plan
    checks: list[Check]  # what has been done


@router.get("/plans")
async def plans(today: date, db: Db, user_id: UserId) -> list[PlannedWeek]:
    """The saved plan for the week that `today` is in, and any later ones, in order.

    `today` is the date where the user is, which the server can't know.
    """
    weeks = []
    for plan in await database.get_current_plans(db, user_id, today):
        logs = await database.get_logs(db, user_id, plan.days[0].date, plan.days[-1].date)
        checks = [Check(session_id=x.session_id, exercise_id=x.exercise_id) for x in logs]
        weeks.append(PlannedWeek(plan=plan, checks=checks))
    return weeks


@router.put("/checks/{session_id}", status_code=204)
async def check(session_id: Id, db: Db, user_id: UserId, exercise_id: ExerciseId = None) -> None:
    """Marks one exercise done, or a whole session if it has no exercises."""
    try:
        await database.check_off(db, user_id, session_id, exercise_id)
    except NotAllowed as error:
        raise HTTPException(404, str(error))


@router.delete("/checks/{session_id}", status_code=204)
async def uncheck(session_id: Id, db: Db, user_id: UserId, exercise_id: ExerciseId = None) -> None:
    """Removes a check mark."""
    await database.uncheck(db, user_id, session_id, exercise_id)
