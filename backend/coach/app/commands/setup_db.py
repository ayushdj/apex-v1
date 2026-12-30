"""Adds the uniqueness rules to the database. Run it with scripts/setup-db.sh."""

import asyncio

from ..repositories import connect, ensure_indexes


async def _main() -> None:
    db = connect()
    try:
        await ensure_indexes(db)
        print(f"Database '{db.name}' is ready.")
    finally:
        await db.client.close()


if __name__ == "__main__":
    asyncio.run(_main())
