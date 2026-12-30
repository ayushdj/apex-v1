"""Chat with the agent in the terminal."""

import asyncio
import os

from ..agents.llm import ModelError
from ..agents.planner import respond
from ..models import Plan
from ..repositories import connect, ensure_indexes

USER = "terminal"


def format_plan(plan: Plan) -> str:
    lines = [f"Week of {plan.week_start:%b %-d} ({plan.status}): {plan.summary}"]
    for day in plan.days:
        lines.append(f"\n  {day.date:%a %b %-d}" + ("" if day.sessions else "  Rest"))
        for s in day.sessions:
            lines.append(f"    {s.title} ({s.type}, {s.minutes} min, {s.intensity})")
            for e in s.exercises:
                amount = e.reps or f"{e.seconds} sec"
                line = f"      [ ] {e.sets} x {amount}  {e.name}"
                if e.weight:
                    line += f", {e.weight.value:g} {e.weight.unit}"
                    line += " (estimate)" if e.weight.is_estimate else ""
                lines.append(line)
    return "\n".join(lines)


def _timezone() -> str:
    # macOS and Linux: /etc/localtime points into the time zone database.
    path = os.path.realpath("/etc/localtime")
    return path.split("zoneinfo/")[-1] if "zoneinfo/" in path else "UTC"


async def main() -> None:
    db = connect()
    await ensure_indexes(db)
    print("Tell Apex about your week. Press Ctrl+D to quit.\n")
    try:
        while True:
            text = (await asyncio.to_thread(input, "You: ")).strip()
            if not text:
                continue
            try:
                reply = await respond(db, USER, text, _timezone())
            except ModelError as error:
                print(f"\nSomething went wrong: {error}\n")
                continue
            print(f"\nApex: {reply.text}\n")
            if reply.draft:
                print(format_plan(reply.draft) + "\n")
            if reply.saved:
                print("[Plan saved]\n")
    except EOFError:
        print()
    finally:
        await db.client.close()


if __name__ == "__main__":
    asyncio.run(main())
