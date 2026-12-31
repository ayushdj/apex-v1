"""Drafts next week for everyone it is time for. Kubernetes runs it every hour around
Sunday, as set in deploy/weekly-plans.yaml."""

import asyncio
import logging

from ..agents.llm import call_model
from ..repositories import connect
from ..services.weekly import draft_weekly_plans


async def main() -> bool:
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s: %(message)s")
    db = connect()
    try:
        result = await draft_weekly_plans(db, call_model)
    finally:
        await db.client.close()
    print(f"drafted {result.drafted}, skipped {result.skipped}, failed {result.failed}")
    return result.failed == 0 or result.drafted > 0


if __name__ == "__main__":
    raise SystemExit(0 if asyncio.run(main()) else 1)
