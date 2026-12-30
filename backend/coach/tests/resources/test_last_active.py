"""When each person last used the app, saved at most once an hour."""

from datetime import timedelta

from pymongo.errors import PyMongoError

from app import repositories
from app.models import now


async def last_active(db, person):
    return (await repositories.get_user(db, person.user_id)).last_active_at


async def test_using_the_app_saves_the_time(db, people):
    me, other = people
    assert await last_active(db, me) is None
    before = now()
    assert (await me.get("/me")).status_code == 200
    assert before <= await last_active(db, me) <= now()
    assert await last_active(db, other) is None


async def test_it_is_saved_at_most_once_an_hour(db, people):
    me, _ = people
    for minutes, saved_again in ((50, False), (70, True)):
        earlier = now() - timedelta(minutes=minutes)
        await db.users.update_one({"_id": me.user_id}, {"$set": {"lastActiveAt": earlier}})
        await me.get("/plans", params={"today": "2026-12-28"})
        assert (await last_active(db, me) > earlier) is saved_again


async def test_a_wrong_token_saves_nothing(db, people):
    me, _ = people
    assert (await me.get("/me", headers={"Authorization": "Bearer wrong"})).status_code == 401
    assert await last_active(db, me) is None


async def test_failing_to_save_it_does_not_break_the_app(people, monkeypatch):
    async def down(*_):
        raise PyMongoError("down")

    monkeypatch.setattr(repositories, "set_last_active", down)
    assert (await people[0].get("/me")).status_code == 200
