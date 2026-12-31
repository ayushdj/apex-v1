"""What the Chat and My Plan pages load, and check marks."""

from datetime import date, timedelta

from app.agents.llm import ModelError
from app.main import app
from app.models import WeekPlan
from app.resources.dependencies import get_model
from app.services import chat, messages, plans
from tests.sample import as_draft, week
from tests.scripted_model import Script, ask_tool

MONDAY = date(2026, 12, 28)


async def saved_plan(db, user_id, start=MONDAY):
    plan = await plans.propose_plan(db, user_id, WeekPlan.model_validate(week(start=start)))
    await messages.add_message(db, user_id, "assistant", "Save it?", plan.id)
    await messages.add_message(db, user_id, "user", "yes")
    return await plans.save_plan(db, user_id, plan.id)


async def test_last_week_and_later_weeks_are_listed(db, people):
    me, other = people
    for weeks in (1, 0, -1, -2):
        await saved_plan(db, me.user_id, MONDAY + timedelta(weeks=weeks))
    for today in (MONDAY, MONDAY + timedelta(days=6)):
        res = await me.get("/plans", params={"today": str(today)})
        assert [w["plan"]["weekStart"] for w in res.json()] == [
            "2026-12-21",
            "2026-12-28",
            "2027-01-04",
        ]
    assert (await other.get("/plans", params={"today": str(MONDAY)})).json() == []


async def test_check_and_uncheck(db, people):
    me, other = people
    plan = await saved_plan(db, me.user_id)
    lift, dance = plan.days[0].sessions[0], plan.days[1].sessions[0]
    squat = {"exerciseId": lift.exercises[0].id}

    async def checks():
        return (await me.get("/plans", params={"today": str(MONDAY)})).json()[0]["checks"]

    for _ in range(2):  # twice counts once
        assert (await me.put(f"/checks/{lift.id}", params=squat)).status_code == 204
    assert (await me.put(f"/checks/{dance.id}")).status_code == 204
    assert await checks() == [
        {"sessionId": lift.id, **squat},
        {"sessionId": dance.id, "exerciseId": None},
    ]
    assert (await me.put(f"/checks/{lift.id}")).status_code == 404  # which exercise?
    assert (await other.put(f"/checks/{dance.id}")).status_code == 404
    await other.delete(f"/checks/{dance.id}")
    assert len(await checks()) == 2

    await me.delete(f"/checks/{lift.id}", params=squat)
    await me.delete(f"/checks/{dance.id}")
    assert await checks() == []


async def test_last_week_can_still_be_ticked(db, people):
    me, _ = people
    dance = (await saved_plan(db, me.user_id)).days[1].sessions[0]
    a_week_later = {"today": str(MONDAY + timedelta(weeks=1))}
    assert (await me.put(f"/checks/{dance.id}")).status_code == 204
    [found] = (await me.get("/plans", params=a_week_later)).json()
    assert found["checks"] == [{"sessionId": dance.id, "exerciseId": None}]


async def test_history_shows_each_draft_as_it_is_now(db, people):
    me, other = people
    plan = await saved_plan(db, me.user_id)
    body = (await me.get("/chat")).json()
    assert [m["text"] for m in body["messages"]] == ["Save it?", "yes"]
    assert body["messages"][0]["plan"]["_id"] == plan.id
    assert body["messages"][0]["plan"]["status"] == "active"
    assert (body["hasMore"], body["answering"]) == (False, False)
    assert (await other.get("/chat")).json()["messages"] == []


async def test_history_loads_older_messages(db, people, monkeypatch):
    me, _ = people
    monkeypatch.setattr(chat, "PAGE", 2)
    for i in range(5):
        await messages.add_message(db, me.user_id, "user", str(i))
    seen, before = [], {}
    while True:
        body = (await me.get("/chat", params=before)).json()
        seen = [m["text"] for m in body["messages"]] + seen
        if not body["hasMore"]:
            break
        before = {"before": body["messages"][0]["createdAt"]}
    assert seen == ["0", "1", "2", "3", "4"]


async def test_a_draft_survives_a_model_failure_after_it(people):
    me, _ = people
    monday = date.today() + timedelta(days=7 - date.today().weekday())
    script = Script(ask_tool("propose_plan", as_draft(week(start=monday))))

    async def fails_second_time(*args):
        if script.seen:
            raise ModelError("down")
        return await script(*args)

    app.dependency_overrides[get_model] = lambda: fails_second_time
    res = await me.post("/chat", json={"text": "Plan my week", "timezone": "UTC"})
    assert res.status_code == 200 and res.json()["draft"]
    last = (await me.get("/chat")).json()["messages"][-1]
    assert last["plan"]["status"] == "draft"
