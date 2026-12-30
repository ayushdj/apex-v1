from pymongo.asynchronous.database import AsyncDatabase

from ..models import Message, Report, ReportReason


async def add_report(
    db: AsyncDatabase, user_id: str, message_id: str, reason: ReportReason
) -> None:
    """Saves a report, or changes the reason if there already is one."""
    report = Report(user_id=user_id, message_id=message_id, reason=reason).to_db()
    del report["reason"]
    await db.reports.update_one(
        {"userId": user_id, "messageId": message_id},
        {"$set": {"reason": reason}, "$setOnInsert": report},
        upsert=True,
    )


async def recent_reports(
    db: AsyncDatabase, limit: int
) -> list[tuple[Report, Message | None, Message]]:
    """For whoever runs Apex: each report, the user's message and the answer."""
    found = []
    async for doc in db.reports.find().sort("createdAt", -1).limit(limit):
        answer = await db.messages.find_one({"_id": doc["messageId"]})
        if not answer:  # the account was deleted a moment ago
            continue
        asked = await db.messages.find_one(
            {
                "userId": doc["userId"],
                "role": "user",
                "createdAt": {"$lt": answer["createdAt"]},
            },
            sort=[("createdAt", -1)],
        )
        found.append(
            (
                Report.model_validate(doc),
                Message.model_validate(asked) if asked else None,
                Message.model_validate(answer),
            )
        )
    return found
