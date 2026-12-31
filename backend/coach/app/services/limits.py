"""Limits on chatting, because every message costs money."""

import logging
import math
from datetime import timedelta

from pymongo.asynchronous.database import AsyncDatabase

from .. import repositories
from ..config import whole_number
from ..models import now
from .errors import TooManyMessages, Unavailable

log = logging.getLogger("uvicorn.error")
DAY = timedelta(hours=24)


async def check_limits(db: AsyncDatabase, user_id: str) -> None:
    """Refuses a new message when the person or the whole app has used its share."""
    limit = whole_number("DAILY_MESSAGES")
    sent = await repositories.nth_latest_sent(db, user_id, limit)
    if sent and (wait := sent + DAY - now()) > timedelta(0):
        hours = math.ceil(wait / timedelta(hours=1))
        raise TooManyMessages(
            f"You've reached the limit of {limit} messages in 24 hours. You can write "
            f"again {'within an hour' if hours == 1 else f'in about {hours} hours'}."
        )
    await check_budget(db)


async def check_budget(db: AsyncDatabase) -> None:
    """Refuses to use the AI once the whole app has spent its share of the month."""
    budget = whole_number("MONTHLY_BUDGET_USD")
    spent = await repositories.spent_this_month(db)
    if spent >= budget:
        log.error("The monthly AI budget is used up: $%.2f of $%d", spent, budget)
        raise Unavailable(
            "The coach has reached its limit for this month. Your saved plans still work."
        )
    if spent >= budget * 0.8:
        log.warning("The monthly AI budget is nearly used up: $%.2f of $%d", spent, budget)
