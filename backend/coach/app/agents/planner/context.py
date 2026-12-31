"""What the model is told at the start of each turn."""

import json
from datetime import date, timedelta
from pathlib import Path

from pymongo.asynchronous.database import AsyncDatabase

from ... import repositories
from ...models import WEEKDAYS, Exercise, Plan, local_now
from ...services.plans import get_shown_draft
from ...services.progress import WEEKS, Progress, SessionReview, get_progress

HISTORY = 30  # messages the model sees
PROMPT = (Path(__file__).parent / "prompt.md").read_text()
WEEKLY = (Path(__file__).parent / "weekly.md").read_text()


def without_ids(value):
    if isinstance(value, dict):
        return {k: without_ids(v) for k, v in value.items() if k != "id"}
    if isinstance(value, list):
        return [without_ids(v) for v in value]
    return value


def describe(plan: Plan | None) -> str:
    if not plan:
        return "none"
    week = plan.model_dump(
        by_alias=True,
        exclude_none=True,
        include={"week_start", "summary", "days"},
    )
    for name, day in zip(WEEKDAYS, week["days"]):
        day["day"] = name
        del day["date"]
    return json.dumps(without_ids(week))


def amount(e: Exercise) -> str:
    """Such as "Goblet squat 3x8 at 40 lb"."""
    text = f"{e.name} {e.sets}x{e.reps or f'{e.seconds} sec'}"
    return text + (f" at {e.weight.value:g} {e.weight.unit}" if e.weight else "")


def _describe_session(session: SessionReview, detailed: bool) -> str:
    text = f"  - {session.date:%a} {session.title}: "
    if session.finished:
        text += "all done"
    elif session.done:
        text += "partly done"
    else:
        return text + "not ticked"
    if detailed and session.done:
        text += f". Did {', '.join(map(amount, session.done))}"
    if session.left:
        text += f". Not ticked: {', '.join(e.name for e in session.left)}"
    return text


def _missed_days(progress: Progress) -> list[str]:
    """Weekdays whose sessions were left in two weeks or more, though the person
    trained on other days."""
    missed = {name: 0 for name in WEEKDAYS}
    for week in progress.weeks:
        if any(s.finished or s.done for s in week.sessions):
            for i in {s.date.weekday() for s in week.sessions if not (s.finished or s.done)}:
                missed[WEEKDAYS[i]] += 1
    return [f"{name} in {n} weeks" for name, n in missed.items() if n > 1]


def describe_progress(progress: Progress, today: date) -> list[str]:
    if not any(w.sessions for w in progress.weeks):
        return ["- What they did before today: no saved plan to compare with."]
    monday = today - timedelta(days=today.weekday())
    lines = [
        f"- What they did, from their ticks in the last {WEEKS} weeks. \"Not ticked\" can "
        "mean missed or forgotten:"
    ]
    for week in progress.weeks:
        ago = (monday - week.week_start).days // 7
        name = ["This week so far", "Last week"][ago] if ago < 2 else f"{ago} weeks ago"
        if not week.sessions:
            continue
        if any(s.finished or s.done for s in week.sessions):
            lines.append(f"  {name}:")
            lines += [_describe_session(s, detailed=ago < 2) for s in week.sessions]
        else:
            left = ", ".join(f"{s.date:%a} {s.title}" for s in week.sessions)
            lines.append(f"  {name}: NOTHING ticked. It had {left}.")
    if missed := _missed_days(progress):
        lines.append(f"- Days they often leave: {', '.join(missed)}.")
    if progress.last_day:
        days = (today - progress.last_day).days
        lines.append(f"- Last day with a tick: {progress.last_day:%a} {progress.last_day}, {days} days ago.")
    else:
        lines.append(f"- They have ticked nothing in the last {WEEKS} weeks.")
    if progress.lifts:
        lines.append("- Each exercise the last time it was ticked:")
    for lift in progress.lifts.values():
        text = f"{amount(lift.done)} on {lift.done_on}" if lift.done else f"{lift.name}: never ticked"
        if lift.left:
            text += f". Not ticked since: {amount(lift.left)} on {lift.left_on}"
        lines.append(f"  - {text}")
    return lines


# Small models follow this better next to the facts than in the prompt alone.
ASK_FIRST = (
    "- STOP before drafting a new week: unless they have said in this chat how the "
    "training above felt, ask that and wait for the answer."
)


async def instructions(
    db: AsyncDatabase, user_id: str, timezone: str, can_ask: bool = True
) -> str:
    """`can_ask` is false when the person isn't there to answer."""
    profile = await repositories.set_timezone(db, user_id, timezone)
    today = local_now(timezone).date()
    monday = today - timedelta(days=today.weekday())
    next_monday = monday + timedelta(days=7)
    facts = profile.model_dump(
        by_alias=True, exclude={"id", "user_id", "updated_at", "timezone"}
    )
    progress = await get_progress(db, user_id, timezone)
    return "\n".join(
        [
            PROMPT,
            "## Right now",
            f"- Today is {today:%A} {today}.",
            f"- This week starts {monday}. Next week starts {next_monday}.",
            f"- Profile (empty or null means unknown): {json.dumps(facts)}",
            f"- Saved plan for this week: "
            f"{describe(await repositories.get_active_plan(db, user_id, monday))}",
            f"- Saved plan for next week: "
            f"{describe(await repositories.get_active_plan(db, user_id, next_monday))}",
            *describe_progress(progress, today),
            *([ASK_FIRST] if can_ask and any(w.sessions for w in progress.weeks) else []),
            f"- Draft waiting for approval: "
            f"{describe(await get_shown_draft(db, user_id))}",
        ]
    )
