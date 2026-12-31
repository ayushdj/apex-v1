"""Prints how many people used Apex, by day and by week. Run it with
scripts/active-users.sh."""

import asyncio

from ..repositories import connect, recent_active_counts


async def main() -> None:
    db = connect()
    try:
        for period, limit in (("day", 14), ("week", 8)):
            print(f"Active people per {period}, newest first:")
            counts = await recent_active_counts(db, period, limit)
            for count in counts:
                print(f"  {count.start:%a %b %d %Y}  {count.people}")
            if not counts:
                print("  (nothing counted yet)")
    finally:
        await db.client.close()


if __name__ == "__main__":
    asyncio.run(main())
