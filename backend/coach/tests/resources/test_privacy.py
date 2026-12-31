"""Two people use the app at once. Neither may see or change what the other has.

Everything a person writes here contains their secret word, so a leak is easy to spot.
"""

import asyncio
from datetime import date, timedelta

import pytest

from app.agents.llm import ModelError
from app.main import app
from app.repositories.users import OWNED
from app.resources.dependencies import get_model
from tests.sample import as_draft, week
from tests.scripted_model import Script, ask_tool, say

TODAY = date.today()
MONDAY = TODAY + timedelta(days=7 - TODAY.weekday())  # next week
SECRETS = ["zebra", "walrus"]


async def send(person, text, *answers):
    script = Script(*answers)
    app.dependency_overrides[get_model] = lambda: script
    res = await person.post("/chat", json={"text": text, "timezone": "UTC"})
    assert res.status_code == 200, res.text
    return res.json(), script


async def draft(person, secret, **changes):
    plan = as_draft(week(summary=f"{secret} plan", start=MONDAY, **changes))
    body, _ = await send(
        person,
        f"I like {secret}s",
        ask_tool("update_profile", {"goals": [f"{secret} goal"]}),
        ask_tool("propose_plan", plan),
        say(f"Save the {secret} plan?"),
    )
    return body["draft"]


async def save(person):
    return (await send(person, "yes", ask_tool("save_plan"), say("Saved.")))[0]["saved"]


async def saved_weeks(person):
    return (await person.get("/plans", params={"today": str(TODAY)})).json()


def targets(plan):
    """The first exercise, and the dance class, which has none."""
    lift, dance = plan["days"][0]["sessions"][0], plan["days"][1]["sessions"][0]
    return [
        (f"/checks/{lift['id']}", {"exerciseId": lift["exercises"][0]["id"]}),
        (f"/checks/{dance['id']}", {}),
    ]


async def report(person, owner):
    """Reports the owner's last answer."""
    answer = (await owner.get("/chat")).json()["messages"][-1]
    assert answer["role"] == "assistant"
    return await person.post("/reports", json={"messageId": answer["id"], "reason": "wrong"})


async def everything_stored(db, user_id):
    """All that the database holds about one person, in every collection. What the AI
    costs is one total for everyone."""
    found = {}
    for name in sorted({*await db.list_collection_names()} - {"spending", "answering"}):
        docs = db[name].find({"$or": [{"userId": user_id}, {"_id": user_id}]}).sort("_id", 1)
        found[name] = [d async for d in docs]
    return found


@pytest.fixture
async def busy(people):
    """Both people have a profile, a saved plan for the same week, a check mark, a
    reported answer and a newer draft. The steps alternate, so neither person's data is always the latest."""
    for person, secret in zip(people, SECRETS):
        await draft(person, secret)
    for person in people:
        [first, _] = targets(await save(person))
        assert (await person.put(first[0], params=first[1])).status_code == 204
        assert (await report(person, person)).status_code == 204
    for person, secret in reversed(list(zip(people, SECRETS))):
        await draft(person, secret)
    return people


@pytest.fixture(params=[0, 1], ids=["first person", "second person"])
def pair(request, busy):
    """Me, my secret, the other person, their secret. Then the other way around."""
    i = request.param
    return busy[i], SECRETS[i], busy[1 - i], SECRETS[1 - i]


async def test_the_app_shows_only_my_data(pair):
    me, mine, other, theirs = pair
    # Every page that can be read. A new endpoint fails here until it is added.
    pages = {"/me": {}, "/chat": {}, "/plans": {"today": str(TODAY)}}
    readable = {path for path, methods in app.openapi()["paths"].items() if "get" in methods}
    assert readable - {"/health", "/privacy"} == set(pages)

    for path, params in pages.items():
        res = await me.get(path, params=params)
        assert res.status_code == 200
        assert (mine in res.text) == (path != "/me")
        assert theirs not in res.text and other.user_id not in res.text, path
    [saved] = await saved_weeks(me)
    assert len(saved["checks"]) == 1

    older = {"before": (await other.get("/chat")).json()["messages"][-1]["createdAt"]}
    assert theirs not in (await me.get("/chat", params=older)).text


async def test_the_coach_is_told_only_about_me(pair):
    me, mine, other, theirs = pair
    _, script = await send(me, "What do you know?", say("Plenty."))
    told = str(script.seen)
    assert f"{mine} goal" in told and f"{mine} plan" in told
    assert theirs not in told and other.user_id not in told


async def test_nothing_i_do_changes_someone_elses_data(db, pair):
    me, mine, other, _ = pair
    [theirs] = await saved_weeks(other)
    before = await everything_stored(db, other.user_id)
    assert set(before) == {"users", *OWNED} and all(before.values())
    assert (await report(me, other)).status_code == 404

    for path, params in targets(theirs["plan"]):
        assert (await me.put(path, params=params)).status_code == 404
        await me.delete(path, params=params)

    new = await draft(me, mine, squat_weight=50)
    saved = await save(me)
    assert saved["_id"] == new["_id"]
    for path, params in targets(saved):
        assert (await me.put(path, params=params)).status_code == 204
        assert (await me.delete(path, params=params)).status_code == 204

    async def broken(*_):
        raise ModelError("down")

    app.dependency_overrides[get_model] = lambda: broken
    res = await me.post("/chat", json={"text": "Hello?", "timezone": "Asia/Tokyo"})
    assert res.status_code == 502
    assert (await me.delete("/me/ai-consent")).status_code == 204
    assert (await me.put("/me/ai-consent")).status_code == 204
    assert (await me.delete("/me/weekly-plans")).status_code == 204
    assert (await me.post("/auth/sign-out")).status_code == 204

    assert await everything_stored(db, other.user_id) == before
    assert (await other.get("/me")).status_code == 200


async def test_same_week_plans_share_nothing(people):
    """A new version keeps the IDs of the one before it, which must be my own."""
    me, other = people
    theirs = await draft(other, SECRETS[1])
    mine = await draft(me, SECRETS[0])
    assert mine["version"] == 1 and mine["replacesPlanId"] is None
    assert not {t[0] for t in targets(mine)} & {t[0] for t in targets(theirs)}


async def test_i_cannot_approve_someone_elses_draft(people):
    me, other = people
    await draft(other, SECRETS[1])
    body, script = await send(me, "yes, save it", ask_tool("save_plan"), say("There's no draft."))
    assert body["saved"] is None and "Not saved" in script.result()["error"]
    assert await saved_weeks(me) == await saved_weeks(other) == []


async def test_waiting_for_an_answer_is_private(people):
    me, other = people
    started, finish = asyncio.Event(), asyncio.Event()

    async def slow(*_):
        started.set()
        await finish.wait()
        return say("Done.")

    app.dependency_overrides[get_model] = lambda: slow
    waiting = asyncio.create_task(other.post("/chat", json={"text": "Hi", "timezone": "UTC"}))
    await asyncio.wait_for(started.wait(), 10)
    assert (await other.get("/chat")).json()["answering"] is True
    assert (await me.get("/chat")).json()["answering"] is False
    await send(me, "Hello", say("Hi."))  # not blocked by the other person's message
    finish.set()
    assert (await waiting).json()["text"] == "Done."


async def test_deleting_my_account_leaves_nothing_of_mine_and_all_of_theirs(db, pair):
    me, mine, other, _ = pair
    before = await everything_stored(db, other.user_id)
    assert (await me.delete("/me")).status_code == 204
    left = await everything_stored(db, me.user_id)
    assert set(left) == {"users", *OWNED} and not any(left.values())
    for name in await db.list_collection_names():  # nor anywhere else
        assert mine not in str([d async for d in db[name].find()]), name
    assert await db.answering.count_documents({}) == 0
    assert (await me.get("/me")).status_code == 401
    assert await everything_stored(db, other.user_id) == before
