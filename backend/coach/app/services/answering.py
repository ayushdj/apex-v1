"""Lets the coach answer one message per person at a time."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from uuid import uuid4

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

from .. import repositories
from .errors import StillAnswering

log = logging.getLogger("uvicorn.error")
RENEW_SECONDS = 10


@asynccontextmanager
async def one_at_a_time(db: AsyncDatabase, user_id: str) -> AsyncIterator[None]:
    """Refuses while the coach is still answering this person."""
    claim_id = str(uuid4())
    if not await repositories.claim_answer(db, user_id, claim_id):
        raise StillAnswering("The coach is still answering your last message.")
    renewing = asyncio.create_task(_keep_renewing(db, user_id, claim_id))
    try:
        yield
    finally:
        renewing.cancel()
        try:
            await repositories.end_claim(db, user_id, claim_id)
        except PyMongoError as error:  # it runs out by itself
            log.warning("Could not end an answer's claim: %s", error)


async def _keep_renewing(db: AsyncDatabase, user_id: str, claim_id: str) -> None:
    while True:
        await asyncio.sleep(RENEW_SECONDS)
        try:
            await repositories.renew_claim(db, user_id, claim_id)
        except PyMongoError as error:
            log.warning("Could not renew an answer's claim: %s", error)
