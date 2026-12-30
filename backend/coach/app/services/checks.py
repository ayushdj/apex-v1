"""Check marks: what the person has done."""

from pymongo.asynchronous.database import AsyncDatabase

from .. import repositories
from ..models import Log
from .errors import NotAllowed


async def check_off(
    db: AsyncDatabase, user_id: str, session_id: str, exercise_id: str | None = None
) -> Log:
    """Marks an exercise done, or a whole session if it has no exercises.
    Doing it twice changes nothing."""
    plan = await repositories.get_active_plan_with_session(db, user_id, session_id)
    if not plan:
        raise NotAllowed("That session isn't in your current plan.")
    day, session = next(
        (d, s) for d in plan.days for s in d.sessions if s.id == session_id
    )
    if session.exercises and exercise_id not in [e.id for e in session.exercises]:
        raise NotAllowed("Choose one of the exercises in that session.")
    if not session.exercises and exercise_id:
        raise NotAllowed("That session has no exercises to check off.")
    log = Log(
        user_id=user_id,
        plan_id=plan.id,
        date=day.date,
        session_id=session_id,
        exercise_id=exercise_id,
    )
    return await repositories.add_log(db, log)


async def uncheck(
    db: AsyncDatabase, user_id: str, session_id: str, exercise_id: str | None = None
) -> None:
    await repositories.delete_log(db, user_id, session_id, exercise_id)
