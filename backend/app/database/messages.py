from datetime import datetime, timedelta

from pymongo.asynchronous.database import AsyncDatabase

from ..models import Message
from .errors import NotAllowed


async def add_message(
    db: AsyncDatabase, user_id: str, role: str, text: str, plan_id: str | None = None
) -> Message:
    if plan_id and not await db.plans.find_one({"_id": plan_id, "userId": user_id}):
        raise NotAllowed("That plan doesn't exist.")
    message = Message(user_id=user_id, role=role, text=text, plan_id=plan_id)
    # Keep times strictly increasing, since the approval check relies on order.
    last = await db.messages.find_one({"userId": user_id}, sort=[("createdAt", -1)])
    if last and last["createdAt"] >= message.created_at:
        message.created_at = last["createdAt"] + timedelta(milliseconds=1)
    await db.messages.insert_one(message.to_db())
    return message


async def recent_messages(
    db: AsyncDatabase, user_id: str, limit: int, before: datetime | None = None
) -> list[Message]:
    """The latest messages, or the latest before a time. Oldest first."""
    match = {"userId": user_id} | ({"createdAt": {"$lt": before}} if before else {})
    cursor = db.messages.find(match).sort("createdAt", -1).limit(limit)
    return [Message.model_validate(d) async for d in cursor][::-1]


async def nth_latest_sent(db: AsyncDatabase, user_id: str, n: int) -> datetime | None:
    """When the user sent their nth latest message, or None if they sent fewer."""
    cursor = db.messages.find({"userId": user_id, "role": "user"})
    async for doc in cursor.sort("createdAt", -1).skip(n - 1).limit(1):
        return doc["createdAt"]
    return None


async def delete_message(db: AsyncDatabase, user_id: str, message_id: str) -> None:
    await db.messages.delete_one({"_id": message_id, "userId": user_id})


async def last_message_with_draft(db: AsyncDatabase, user_id: str) -> dict | None:
    """The last message that showed the user a draft."""
    return await db.messages.find_one(
        {"userId": user_id, "role": "assistant", "planId": {"$exists": True}},
        sort=[("createdAt", -1)],
    )
