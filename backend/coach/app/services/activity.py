"""Who uses Apex, and how many people do. Days are in UTC, and weeks start on Monday."""

import logging
from datetime import datetime, time, timedelta, timezone

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

from .. import repositories
from ..models import ActiveCount, now

log = logging.getLogger("uvicorn.error")
SAVE_EVERY = timedelta(hours=1)


def _today() -> datetime:
    return datetime.combine(now().date(), time(), timezone.utc)


async def record_active(db: AsyncDatabase, user_id: str) -> None:
    """Saves that someone is using the app: once an hour, and again on a new day."""
    today = _today()
    try:
        await repositories.set_last_active(
            db, user_id, now(), today, unless_since=max(today, now() - SAVE_EVERY)
        )
    except PyMongoError as error:  # not worth failing their request for
        log.warning("Could not save when someone was last active: %s", error)


async def save_active_counts(db: AsyncDatabase) -> list[ActiveCount]:
    """Counts who was active yesterday and, on Mondays, last week. Gives the same answer
    whenever it runs that day.

    A week is counted by itself, because adding up its days would count someone who came
    on three days three times.
    """
    today = _today()
    days = {"day": 1} | ({"week": 7} if today.weekday() == 0 else {})
    counts = []
    for period, length in days.items():
        start = today - timedelta(days=length)
        count = ActiveCount(
            id=f"{period} {start:%Y-%m-%d}",
            period=period,
            start=start.date(),
            people=await repositories.count_active(db, start, today),
        )
        await repositories.set_active_count(db, count)
        counts.append(count)
    return counts
