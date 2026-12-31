"""When each person last used the app, and how many people did each day and week."""

from datetime import datetime, timedelta, timezone

import pytest
from pymongo.errors import PyMongoError

from app import repositories
from app.services import activity
from app.services.activity import save_active_counts

MONDAY = datetime(2026, 12, 28, tzinfo=timezone.utc)


@pytest.fixture
def at(monkeypatch):
    """Sets the time, in hours after Monday began."""

    def set_time(hours):
        time = MONDAY + timedelta(hours=hours)
        monkeypatch.setattr(activity, "now", lambda: time)
        return time

    return set_time


async def last_active(db, person):
    return (await repositories.get_user(db, person.user_id)).last_active_at


async def use(person):
    assert (await person.get("/me")).status_code == 200


async def test_using_the_app_saves_the_time_once_an_hour(db, people, at):
    me, other = people
    assert await last_active(db, me) is None
    first = at(10)
    await use(me)
    at(10.8)
    await use(me)
    assert await last_active(db, me) == first
    later = at(11.2)
    await use(me)
    assert await last_active(db, me) == later
    assert await last_active(db, other) is None


async def test_a_wrong_token_saves_nothing(db, people):
    me, _ = people
    assert (await me.get("/me", headers={"Authorization": "Bearer wrong"})).status_code == 401
    assert await last_active(db, me) is None


async def test_failing_to_save_it_does_not_break_the_app(people, monkeypatch):
    async def down(*_, **__):
        raise PyMongoError("down")

    monkeypatch.setattr(repositories, "set_last_active", down)
    await use(people[0])


async def test_each_day_is_counted_once_per_person(db, people, at):
    me, other = people
    for hours in (1, 9, 23.9):
        at(hours)
        await use(me)
    at(12)
    await use(other)

    # Both are back before the count, minutes after midnight and again later.
    for hours in (24.02, 30):
        at(hours)
        await use(me)
        await use(other)
        [day] = await save_active_counts(db)
        assert (day.period, str(day.start), day.people) == ("day", "2026-12-28", 2)

    at(48.1)  # nobody has been back yet
    [day] = await save_active_counts(db)
    assert (str(day.start), day.people) == ("2026-12-29", 2)
    at(72.1)
    assert [c.people for c in await save_active_counts(db)] == [0]
    saved = await repositories.recent_active_counts(db, "day", 10)
    assert [(str(c.start), c.people) for c in saved] == [
        ("2026-12-30", 0),
        ("2026-12-29", 2),
        ("2026-12-28", 2),
    ]


async def test_a_week_counts_each_person_once(db, people, at):
    me, other = people
    at(-1)  # the Sunday before
    await use(me)
    await use(other)
    for hours in (10, 34, 100):  # one person, on three days
        at(hours)
        await use(me)
    at(7 * 24 + 0.01)  # both are back the next Monday, just before the count
    await use(me)
    await use(other)
    counts = await save_active_counts(db)
    assert [(c.period, str(c.start), c.people) for c in counts] == [
        ("day", "2027-01-03", 0),
        ("week", "2026-12-28", 1),
    ]


async def test_counts_hold_nothing_about_anyone(db, people, at):
    at(1)
    await use(people[0])
    at(25)
    await save_active_counts(db)
    assert await db.activeCounts.find_one() == {
        "_id": "day 2026-12-28",
        "period": "day",
        "start": "2026-12-28",
        "people": 1,
    }
