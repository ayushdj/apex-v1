"""The account page: AI permission, deleting everything and reporting answers."""

import asyncio

import httpx

from app import repositories
from app.main import app
from app.resources.dependencies import get_model
from tests.scripted_model import Script, say

HELLO = {"text": "Hello", "timezone": "UTC"}


def model(*answers):
    script = Script(*answers)
    app.dependency_overrides[get_model] = lambda: script
    return script


async def test_nothing_is_sent_to_the_ai_without_permission(db, people):
    me, _ = people
    await db.users.update_one({"_id": me.user_id}, {"$unset": {"aiConsentAt": ""}})  # as when new
    script = model(say("Hi."), say("Hi again."))
    assert (await me.get("/me")).json() == {
        "name": "me",
        "email": "me@example.com",
        "aiConsent": False,
        "weeklyPlans": True,
        "contactEmail": "help@example.com",
    }
    assert (await me.post("/chat", json=HELLO)).status_code == 403
    assert not script.seen and not (await me.get("/chat")).json()["messages"]

    assert (await me.put("/me/ai-consent")).status_code == 204
    assert (await me.get("/me")).json()["aiConsent"] is True
    assert (await me.post("/chat", json=HELLO)).status_code == 200

    assert (await me.delete("/me/ai-consent")).status_code == 204  # taken back
    assert (await me.post("/chat", json=HELLO)).status_code == 403
    assert len(script.seen) == 1
    assert len((await me.get("/chat")).json()["messages"]) == 2  # still readable


async def test_weekly_plans_can_be_turned_off_and_on(people):
    me, other = people

    async def wanted(person):
        return (await person.get("/me")).json()["weeklyPlans"]

    assert (await me.delete("/me/weekly-plans")).status_code == 204
    assert (await wanted(me), await wanted(other)) == (False, True)
    assert (await me.put("/me/weekly-plans")).status_code == 204
    assert await wanted(me) is True


async def test_a_new_account_starts_without_permission(db):
    user = await repositories.get_or_create_google_user(db, "new", "new@example.com", "New")
    assert user.ai_consent_at is None


async def test_an_account_cannot_be_deleted_during_an_answer(db, people):
    me, _ = people
    started, finish = asyncio.Event(), asyncio.Event()

    async def slow(*_):
        started.set()
        await finish.wait()
        return say("Done.")

    app.dependency_overrides[get_model] = lambda: slow
    waiting = asyncio.create_task(me.post("/chat", json=HELLO))
    await asyncio.wait_for(started.wait(), 10)
    assert (await me.delete("/me")).status_code == 409
    finish.set()
    assert (await waiting).status_code == 200
    assert (await me.delete("/me")).status_code == 204
    assert await db.messages.count_documents({}) == 0


async def test_signing_in_after_deleting_makes_a_new_account(db, people):
    me, _ = people
    await me.delete("/me")
    again = await repositories.get_or_create_google_user(db, "me", "me@example.com", "me")
    assert again.id != me.user_id and again.ai_consent_at is None


async def test_reporting_an_answer(db, people):
    me, _ = people
    model(say("Lift with your back."))
    await me.post("/chat", json={"text": "How do I lift?", "timezone": "UTC"})
    mine, answer = (await me.get("/chat")).json()["messages"]

    async def report(message, reason):
        body = {"messageId": message["id"], "reason": reason}
        return (await me.post("/reports", json=body)).status_code

    assert await report(answer, "wrong") == await report(answer, "unsafe") == 204
    assert await report(mine, "wrong") == 404  # only the coach's answers
    assert await report(answer, "nonsense") == 422
    [(found, asked, said)] = await repositories.recent_reports(db, 10)
    assert (found.reason, asked.text) == ("unsafe", "How do I lift?")
    assert said.text == "Lift with your back."


async def test_anyone_can_read_the_privacy_policy(people):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as stranger:
        page = await stranger.get("/privacy")
        assert (await stranger.delete("/me")).status_code == 401
    assert page.status_code == 200 and page.headers["content-type"].startswith("text/html")
    assert "mailto:help@example.com" in page.text and "after 30 days" in page.text
    assert "{{" not in page.text
