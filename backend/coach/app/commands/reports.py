"""Prints the answers people reported. Run it with scripts/reports.sh."""

import asyncio

from ..repositories import connect, recent_reports


async def main() -> None:
    db = connect()
    try:
        reports = await recent_reports(db, 50)
        for report, asked, answer in reports:
            print(f"--- {report.created_at:%Y-%m-%d %H:%M} UTC, reason: {report.reason}")
            print(f"They wrote: {asked.text if asked else '(nothing)'}")
            print(f"Apex: {answer.text}\n")
        print(f"{len(reports)} reported answers, newest first.")
    finally:
        await db.client.close()


if __name__ == "__main__":
    asyncio.run(main())
