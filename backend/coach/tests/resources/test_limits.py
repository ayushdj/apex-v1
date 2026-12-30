"""Limits on chatting: per person each day, and for everyone each month."""

from datetime import timedelta

import pytest

from app import repositories
from app.agents.llm import ModelError
from app.main import app
from app.models import now
from app.resources.dependencies import get_model
from tests.scripted_model import say


@pytest.fixture(autouse=True)
def limits(people, monkeypatch):
    monkeypatch.setenv("DAILY_MESSAGES", "2")
    monkeypatch.setenv("MONTHLY_BUDGET_USD", "10")


@pytest.fixture
def calls():
    """How often the model was asked."""
    calls = []

    async def model(*_):
        calls.append(1)
        return say("Hi.") | {"cost": 4}

    app.dependency_overrides[get_model] = lambda: model
    return calls


async def send(person):
    return await person.post("/chat", json={"text": "Hello", "timezone": "UTC"})


async def test_each_person_has_a_daily_limit(db, people, calls):
    me, other = people
    assert [(await send(me)).status_code for _ in range(3)] == [200, 200, 429]
    assert len(calls) == 2
    assert (await send(other)).status_code == 200  # theirs is separate

    first = await db.messages.find_one({"userId": me.user_id, "role": "user"})

    async def first_sent(ago):
        await db.messages.update_one({"_id": first["_id"]}, {"$set": {"createdAt": now() - ago}})

    await first_sent(timedelta(hours=20, minutes=30))
    res = await send(me)
    assert res.status_code == 429
    assert "limit of 2 messages" in res.text and "in about 4 hours" in res.text
    await first_sent(timedelta(hours=23, minutes=30))
    assert "within an hour" in (await send(me)).text
    await first_sent(timedelta(hours=24, minutes=1))
    await db.spending.delete_many({})
    assert (await send(me)).status_code == 200
    assert (await me.get("/chat")).status_code == 200


async def test_a_message_that_failed_does_not_count(people):
    me, _ = people

    async def broken(*_):
        raise ModelError("down")

    app.dependency_overrides[get_model] = lambda: broken
    assert [(await send(me)).status_code for _ in range(3)] == [502] * 3


async def test_the_coach_stops_when_the_month_is_used_up(db, people, calls, monkeypatch):
    monkeypatch.setenv("DAILY_MESSAGES", "50")
    me, other = people
    assert [(await send(p)).status_code for p in (me, other, me)] == [200] * 3  # $12 in all
    res = await send(other)
    assert res.status_code == 503 and "saved plans still work" in res.text
    assert len(calls) == 3
    assert (await other.get("/plans", params={"today": "2026-12-28"})).status_code == 200

    [doc] = [d async for d in db.spending.find()]
    await db.spending.delete_many({})
    await db.spending.insert_one(doc | {"_id": "2020-01"})  # an earlier month
    assert (await send(other)).status_code == 200
    assert await repositories.spent_this_month(db) == 4
