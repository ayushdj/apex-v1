"""Adds the uniqueness rules to the database. Run with: python -m app.database"""

import asyncio

from . import connect, ensure_indexes


async def _main() -> None:
    db = connect()
    try:
        await ensure_indexes(db)
        print(f"Database '{db.name}' is ready.")
    finally:
        await db.client.close()


if __name__ == "__main__":
    asyncio.run(_main())
