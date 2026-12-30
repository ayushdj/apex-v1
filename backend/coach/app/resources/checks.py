"""/checks: marking exercises done."""

from typing import Annotated

from fastapi import APIRouter, Path, Query

from ..services import checks as service
from .dependencies import Db, UserId

router = APIRouter()

Id = Annotated[str, Path(max_length=64)]
ExerciseId = Annotated[
    str | None,
    Query(alias="exerciseId", max_length=64, description="Leave out if the session has none"),
]


@router.put("/checks/{session_id}", status_code=204)
async def check(session_id: Id, db: Db, user_id: UserId, exercise_id: ExerciseId = None) -> None:
    """Marks one exercise done, or a whole session if it has no exercises."""
    await service.check_off(db, user_id, session_id, exercise_id)


@router.delete("/checks/{session_id}", status_code=204)
async def uncheck(session_id: Id, db: Db, user_id: UserId, exercise_id: ExerciseId = None) -> None:
    """Removes a check mark."""
    await service.uncheck(db, user_id, session_id, exercise_id)
