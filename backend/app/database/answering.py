"""Whose last message is being answered, shared by every running copy of the server.

A claim runs out by itself unless it is renewed, so a server that crashes halfway
doesn't lock anyone out of the chat.
"""

from datetime import timedelta

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from ..models import now

CLAIM = timedelta(seconds=30)


async def claim_answer(db: AsyncDatabase, user_id: str, claim_id: str) -> bool:
    """Starts answering this person, unless an answer is already on its way."""
    try:
        # With a claim that still counts, this tries to add a second one and fails.
        await db.answering.update_one(
            {"_id": user_id, "until": {"$lte": now()}},
            {"$set": {"claimId": claim_id, "until": now() + CLAIM}},
            upsert=True,
        )
        return True
    except DuplicateKeyError:
        return False


async def renew_claim(db: AsyncDatabase, user_id: str, claim_id: str) -> None:
    await db.answering.update_one(
        {"_id": user_id, "claimId": claim_id}, {"$set": {"until": now() + CLAIM}}
    )


async def end_claim(db: AsyncDatabase, user_id: str, claim_id: str) -> None:
    await db.answering.delete_one({"_id": user_id, "claimId": claim_id})


async def is_answering(db: AsyncDatabase, user_id: str) -> bool:
    claim = await db.answering.find_one({"_id": user_id, "until": {"$gt": now()}})
    return claim is not None
