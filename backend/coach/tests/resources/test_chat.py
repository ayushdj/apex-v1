import asyncio
from datetime import date, timedelta

import httpx
import pytest
from pymongo.errors import ServerSelectionTimeoutError

from app import repositories
from app.agents.llm import ModelError
from app.main import app
from app.resources.dependencies import get_db, get_model
from app.services import auth
from tests.sample import as_draft, week
from tests.scripted_model import Script, ask_tool, say

MONDAY = date.today() + timedelta(days=7 - date.today().weekday())  # next week


@pytest.fixture
async def user(db):
    user = await repositories.get_or_create_google_user(db, "g1", "a@example.com", "A")
    await repositories.set_ai_consent(db, user.id, True)
    return user


@pytest.fixture
async def send(db, user):
    """Posts a message, with the model giving these answers."""
    token = await auth.create_login(db, user.id, days=1)
    app.dependency_overrides[get_db] = lambda: db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as http:

        async def post(
            text, *answers, model=None, timezone="America/New_York", token=token
        ):
            app.dependency_overrides[get_model] = lambda: model or Script(*answers)
            return await http.post(
                "/chat",
                json={"text": text, "timezone": timezone},
                headers={"Authorization": f"Bearer {token}"} if token else {},
            )

        yield post
    app.dependency_overrides.clear()


async def test_draft_then_approve(send, db, user):
    res = await send(
        "Plan my week",
        ask_tool("propose_plan", as_draft(week(start=MONDAY))),
        say("Shall I save it?"),
    )
    assert res.status_code == 200
    body = res.json()
    assert (body["text"], body["saved"]) == ("Shall I save it?", None)
    assert body["draft"]["status"] == "draft"
    assert body["draft"]["weekStart"] == str(MONDAY)

    body = (await send("yes", ask_tool("save_plan"), say("Saved!"))).json()
    assert body["draft"] is None and body["saved"]["status"] == "active"
    assert await db.plans.count_documents({"userId": user.id, "status": "active"}) == 1


@pytest.mark.parametrize("token", [None, "made-up"])
async def test_needs_to_be_signed_in(send, db, token):
    assert (await send("hi", say("hello"), token=token)).status_code == 401
    assert await db.messages.count_documents({}) == 0


@pytest.mark.parametrize(
    "bad", [{"text": "  "}, {"text": "x" * 4001}, {"text": "hi", "timezone": "Mars"}]
)
async def test_rejects_bad_requests(send, bad):
    assert (await send(**bad)).status_code == 422


async def test_model_failure_hides_the_details(send, db):
    async def broken(*_):
        raise ModelError("secret provider details")

    res = await send("hi", model=broken)
    assert res.status_code == 502
    assert "secret" not in res.text
    assert await db.messages.count_documents({}) == 0  # so it can be sent again
    # The failure doesn't leave the user locked out.
    assert (await send("hi", say("hello"))).status_code == 200


async def test_one_message_at_a_time(send):
    started, finish = asyncio.Event(), asyncio.Event()

    async def slow(*_):
        started.set()
        await finish.wait()
        return say("done")

    first = asyncio.create_task(send("one", model=slow))
    await asyncio.wait_for(started.wait(), 10)
    assert (await send("two", say("no"))).status_code == 409
    finish.set()
    assert (await first).json()["text"] == "done"


async def test_database_failure_hides_the_details(send, monkeypatch):
    async def down(*_):
        raise ServerSelectionTimeoutError("secret-host:27017")

    monkeypatch.setattr(repositories, "add_message", down)
    res = await send("hi", say("Hello."))
    assert res.status_code == 503 and "secret" not in res.text
