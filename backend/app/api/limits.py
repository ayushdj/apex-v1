"""Limits on chatting, because every message costs money."""

import logging
import math
from datetime import timedelta

from fastapi import HTTPException
from pymongo.asynchronous.database import AsyncDatabase

from .. import database
from ..config import whole_number
from ..models import now

log = logging.getLogger("uvicorn.error")
DAY = timedelta(hours=24)


async def check_limits(db: AsyncDatabase, user_id: str) -> None:
    """Refuses a new message when the person or the whole app has used its share."""
    limit = whole_number("DAILY_MESSAGES")
    sent = await database.nth_latest_sent(db, user_id, limit)
    if sent and (wait := sent + DAY - now()) > timedelta(0):
        hours = math.ceil(wait / timedelta(hours=1))
        raise HTTPException(
            429,
            f"You've reached the limit of {limit} messages in 24 hours. You can write "
            f"again {'within an hour' if hours == 1 else f'in about {hours} hours'}.",
        )

    budget = whole_number("MONTHLY_BUDGET_USD")
    spent = await database.spent_this_month(db)
    if spent >= budget:
        log.error("The monthly AI budget is used up: $%.2f of $%d", spent, budget)
        raise HTTPException(
            503,
            "The coach has reached its limit for this month. Your saved plans still work.",
        )
    if spent >= budget * 0.8:
        log.warning("The monthly AI budget is nearly used up: $%.2f of $%d", spent, budget)
