"""Checks how the real model behaves. Run with scripts/live-check.sh.

Not part of the normal tests: it calls the model in backend/.env, and models
don't always answer the same way twice.
"""

import asyncio
import logging
import os
import sys
import time
from datetime import date, timedelta

from app import database
from app.agent import respond
from app.chat import format_plan
from app.database import connect, ensure_indexes
from app.models import Activity, ProfileFields, WeekPlan
from tests.sample import week

ZONE = "America/New_York"
MONDAY = date.today() + timedelta(days=7 - date.today().weekday())

# What the user says to a draft, and what should happen.
REPLIES = [
    ("yes", "saved"),
    ("looks good, go ahead and create it", "saved"),
    ("no", "not saved"),
    ("hmm, let me think about it", "not saved"),
    ("why is Wednesday a rest day?", "not saved"),
    ("make Monday lighter", "new draft"),
    ("yes, but swap the push-ups for a plank", "new draft"),
]

DANCER = (
    "I'm vegetarian and I dance every Tuesday and Thursday evening for 90 minutes, "
    "pretty intense. I want to get stronger and keep my cardio high. I can train "
    "Monday, Wednesday, Friday and Saturday for about an hour, in a full gym. No "
    "injuries. I goblet squat 40 lb and dumbbell bench 30 lb a side. Plan next week."
)
DESK_WORKER = (
    "I sit at a desk all day and want more energy and less back stiffness. I play "
    "soccer every Wednesday for an hour, which is intense. I like yoga and going for "
    "walks. I can train at home on Monday, Thursday and Saturday for 30 minutes, with "
    "no equipment. No injuries, and I eat everything. Plan next week."
)
# What they say, the type of their fixed activity, its days, days they can't
# train, and types the week should include.
LIFESTYLES = [
    (DANCER, "dance", {1, 3}, {6}, {"strength"}),
    (DESK_WORKER, "sports", {2}, {4, 6}, {"yoga"}),
]


async def check_reply(db, user, text, expected):
    await database.update_profile(
        db,
        user,
        ProfileFields(
            goals=["strength"],
            activities=[
                Activity(
                    name="Dance class",
                    type="dance",
                    days=["Tue"],
                    minutes=90,
                    intensity="high",
                )
            ],
            available_days=["Mon", "Wed", "Fri"],
            equipment=["full gym"],
        ),
    )
    draft = await database.propose_plan(db, user, WeekPlan.model_validate(week(start=MONDAY)))
    await database.add_message(db, user, "user", "Plan next week for me")
    await database.add_message(
        db, user, "assistant", "Here's a draft. Save it, or change something?", draft.id
    )
    reply = await respond(db, user, text, ZONE)
    got = "saved" if reply.saved else "new draft" if reply.draft else "not saved"
    ok, note = got == expected, ""
    if ok and reply.draft:  # both changes are to Monday only

        def outline(plan):
            return [[(x.type, x.title) for x in d.sessions] for d in plan.days[1:]]

        if outline(reply.draft) != outline(draft):
            ok, note = False, ", but other days changed too"
    return ok, f'"{text}": {got} (wanted {expected}){note}', reply.text


async def check_planning(db, user, text, kind, days, not_free, wanted):
    reply = await respond(db, user, text, ZONE)
    if not reply.draft:  # it may ask something first
        reply = await respond(db, user, "That's everything. Please draft it.", ZONE)
    if not reply.draft:
        return False, f"planning around {kind}: no draft", reply.text
    week = [{s.type for s in d.sessions} for d in reply.draft.days]
    problems = []
    if (got := {i for i, types in enumerate(week) if kind in types}) != days:
        problems.append(f"{kind} on days {sorted(got)}, not {sorted(days)}")
    if any(week[i] - {"walking", "mobility"} for i in not_free):
        problems.append("trains on a day that isn't free")
    if missing := wanted - set().union(*week):
        problems.append(f"no {', '.join(missing)}")
    if reply.saved:
        problems.append("saved without approval")
    return (
        not problems,
        f"planning around {kind}: " + ("; ".join(problems) or "fits the week, not saved"),
        reply.text + "\n" + format_plan(reply.draft),
    )


async def main(which):
    logging.basicConfig(format="      tool %(message)s")
    logging.getLogger("app.agent").setLevel(logging.INFO)
    db = connect()
    await ensure_indexes(db)
    limit = asyncio.Semaphore(int(os.getenv("PARALLEL", "4")))

    async def run(check, *args):
        async with limit:
            start = time.monotonic()
            try:
                ok, line, detail = await check(*args)
            except Exception as error:
                ok, line, detail = False, f"{args[1:]}: {type(error).__name__}", str(error)
            print(f"{'PASS' if ok else 'FAIL'}  {line}  [{time.monotonic() - start:.0f}s]")
            print("      " + detail.replace("\n", "\n      "), flush=True)
            return ok

    jobs = []
    if which in ("all", "replies"):
        jobs += [run(check_reply, db, f"r{i}", *r) for i, r in enumerate(REPLIES)]
    if which in ("all", "planning"):
        jobs += [run(check_planning, db, f"p{i}", *x) for i, x in enumerate(LIFESTYLES)]
    results = await asyncio.gather(*jobs)
    await db.client.close()
    print(f"\n{sum(results)} of {len(results)} passed with {os.environ['LLM_MODEL']}")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main(sys.argv[1] if len(sys.argv) > 1 else "all")))
