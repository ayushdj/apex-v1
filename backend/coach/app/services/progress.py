"""What someone did in the last few weeks, from their saved plans and check marks.

A tick means "done as planned". The lack of one only means "not ticked": people forget."""

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from zoneinfo import ZoneInfo

from pymongo.asynchronous.database import AsyncDatabase

from .. import repositories
from ..models import Exercise, Log, Plan, Session, local_now

WEEKS = 4  # before this one


@dataclass
class SessionReview:
    date: date
    title: str
    finished: bool  # everything in it is ticked
    done: list[Exercise]  # as they were planned when they were ticked
    left: list[Exercise]  # not ticked, on a day that is over


@dataclass
class WeekReview:
    week_start: date
    sessions: list[SessionReview]  # in order, without ones that are still to come


@dataclass
class Lift:
    """The last time an exercise was ticked, and the last time it was left."""

    name: str
    done: Exercise | None = None
    done_on: date | None = None
    left: Exercise | None = None  # only if that was later
    left_on: date | None = None


@dataclass
class Progress:
    weeks: list[WeekReview]  # saved weeks only, oldest first, and this one so far
    lifts: dict[frozenset[str], Lift]  # by `exercise_key`
    last_day: date | None  # the last day with a tick


def exercise_key(name: str) -> frozenset[str]:
    """The same for "Push-up" and "push ups", or "Bench press, dumbbell" and
    "Dumbbell bench press"."""
    words = re.findall(r"[a-z0-9]+", name.lower())
    return frozenset(re.sub(r"(?<=[^s])s$", "", w) for w in words)


def _review_week(
    versions: list[Plan], logs: list[Log], today: date, zone: ZoneInfo
) -> WeekReview:
    """`versions` are all the plans that were saved for one week."""
    plans = {p.id: p for p in versions}
    saved_on = min(p.approved_at for p in versions).astimezone(zone).date()
    ticks: dict[str, list[Log]] = defaultdict(list)
    for log in logs:
        if log.plan_id in plans:
            ticks[log.session_id].append(log)

    def review(day: date, session: Session, removed: bool = False) -> SessionReview | None:
        ticked = ticks.pop(session.id, [])
        # A plan can change after something was ticked, so look up what it said then.
        done = [
            e
            for log in ticked
            for d in plans[log.plan_id].days
            for s in d.sessions
            for e in s.exercises
            if s.id == log.session_id and e.id == log.exercise_id
        ]
        ids = {log.exercise_id for log in ticked}
        rest = [e for e in session.exercises if e.id not in ids]
        # The plan may have been saved after that day's training.
        over = saved_on < day < today
        if not ticked and not over:
            return None
        return SessionReview(
            date=day,
            title=session.title,
            finished=bool(ticked) and not rest,
            done=done,
            left=rest if over and not removed else [],
        )

    found = []
    # The active plan is the newest. Sessions that were ticked and later taken out of
    # the plan still happened.
    for plan in reversed(versions):
        for day in plan.days:
            for session in day.sessions:
                if plan.status == "active":
                    found.append(review(day.date, session))
                elif session.id in ticks:
                    found.append(review(day.date, session, removed=True))
    return WeekReview(
        week_start=versions[0].week_start,
        sessions=sorted((r for r in found if r), key=lambda r: r.date),
    )


def _find_lifts(weeks: list[WeekReview]) -> dict[frozenset[str], Lift]:
    lifts: dict[frozenset[str], Lift] = {}
    for session in (s for w in weeks for s in w.sessions):
        for e in session.left:
            lift = lifts.setdefault(exercise_key(e.name), Lift(e.name))
            lift.left, lift.left_on = e, session.date
        for e in session.done:
            lift = lifts.setdefault(exercise_key(e.name), Lift(e.name))
            lift.name, lift.done, lift.done_on = e.name, e, session.date
            lift.left = lift.left_on = None
    return lifts


async def get_progress(db: AsyncDatabase, user_id: str, timezone: str) -> Progress:
    zone = ZoneInfo(timezone)
    today = local_now(timezone).date()
    monday = today - timedelta(days=today.weekday())
    first = monday - timedelta(weeks=WEEKS)
    versions: dict[date, list[Plan]] = defaultdict(list)
    for plan in await repositories.get_saved_versions(db, user_id, first, monday):
        versions[plan.week_start].append(plan)
    logs = await repositories.get_logs(db, user_id, first, monday + timedelta(days=6))
    weeks = [
        _review_week(plans, [x for x in logs if 0 <= (x.date - start).days < 7], today, zone)
        for start, plans in versions.items()
    ]
    return Progress(
        weeks=weeks,
        lifts=_find_lifts(weeks),
        # Something planned for later this week can be done, and ticked, early.
        last_day=max((min(x.date, today) for x in logs), default=None),
    )
