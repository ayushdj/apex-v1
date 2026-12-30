"""What the model is told at the start of each turn."""

import json
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

from pymongo.asynchronous.database import AsyncDatabase

from ... import repositories
from ...models import WEEKDAYS, Plan
from ...services.plans import get_shown_draft

HISTORY = 30  # messages the model sees
PROMPT = (Path(__file__).parent / "prompt.md").read_text()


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


async def instructions(db: AsyncDatabase, user_id: str, timezone: str) -> str:
    profile = await repositories.set_timezone(db, user_id, timezone)
    today = datetime.now(ZoneInfo(timezone)).date()
    monday = today - timedelta(days=today.weekday())
    next_monday = monday + timedelta(days=7)
    facts = profile.model_dump(
        by_alias=True, exclude={"id", "user_id", "updated_at", "timezone"}
    )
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
            f"- Draft waiting for approval: "
            f"{describe(await get_shown_draft(db, user_id))}",
        ]
    )
