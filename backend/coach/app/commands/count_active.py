"""Saves how many people used Apex yesterday and, on Mondays, last week. Kubernetes runs
it every day, as set in deploy/active-counts.yaml."""

import asyncio

from ..repositories import connect
from ..services.activity import save_active_counts


async def main() -> None:
    db = connect()
    try:
        for count in await save_active_counts(db):
            print(f"{count.period} from {count.start}: {count.people} active")
    finally:
        await db.client.close()


if __name__ == "__main__":
    asyncio.run(main())
