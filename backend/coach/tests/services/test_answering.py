"""One answer per person at a time, however many copies of the server are running."""

import asyncio

import pytest

from app import repositories
from app.models import now
from app.repositories.answering import CLAIM
from app.services import answering
from app.services.answering import one_at_a_time
from app.services.errors import StillAnswering


async def crashed_server(db, user_id):
    """Leaves a claim behind that ran out, as a server that stopped halfway would."""
    assert await repositories.claim_answer(db, user_id, "crashed")
    await db.answering.update_one({"_id": user_id}, {"$set": {"until": now()}})


async def test_only_one_server_gets_to_answer(db):
    claims = [repositories.claim_answer(db, "me", f"server {n}") for n in range(20)]
    assert sum(await asyncio.gather(*claims)) == 1
    assert await repositories.is_answering(db, "me")
    assert not await repositories.is_answering(db, "other")
    assert await repositories.claim_answer(db, "other", "server 1")


async def test_a_crashed_server_locks_nobody_out(db):
    await crashed_server(db, "me")
    assert not await repositories.is_answering(db, "me")
    claims = [repositories.claim_answer(db, "me", f"server {n}") for n in range(20)]
    assert sum(await asyncio.gather(*claims)) == 1


async def test_a_late_server_cannot_end_or_renew_someone_elses_claim(db):
    await crashed_server(db, "me")
    assert await repositories.claim_answer(db, "me", "new")
    claim = await db.answering.find_one()
    await repositories.renew_claim(db, "me", "crashed")
    await repositories.end_claim(db, "me", "crashed")
    assert await db.answering.find_one() == claim


async def test_a_long_answer_keeps_its_claim(db, monkeypatch):
    monkeypatch.setattr(answering, "RENEW_SECONDS", 0.05)
    async with one_at_a_time(db, "me"):
        await db.answering.update_one({"_id": "me"}, {"$set": {"until": now()}})
        await asyncio.sleep(0.5)
        assert await repositories.is_answering(db, "me")
        with pytest.raises(StillAnswering):
            async with one_at_a_time(db, "me"):
                pass
        assert await repositories.is_answering(db, "me")  # being refused doesn't end it
    await asyncio.sleep(0.2)
    assert await db.answering.count_documents({}) == 0
    assert answering.RENEW_SECONDS < CLAIM.total_seconds()


async def test_a_failed_answer_ends_its_claim(db):
    with pytest.raises(ValueError):
        async with one_at_a_time(db, "me"):
            raise ValueError
    assert not await repositories.is_answering(db, "me")
