from datetime import datetime, timedelta

from pymongo.asynchronous.database import AsyncDatabase

from ..models import Message


async def add_message(db: AsyncDatabase, message: Message) -> Message:
    # Keep times strictly increasing, since the approval check relies on order.
    last = await db.messages.find_one(
        {"userId": message.user_id}, sort=[("createdAt", -1)]
    )
    if last and last["createdAt"] >= message.created_at:
        message.created_at = last["createdAt"] + timedelta(milliseconds=1)
    await db.messages.insert_one(message.to_db())
    return message


async def get_answer(db: AsyncDatabase, user_id: str, message_id: str) -> Message | None:
    """One of the coach's messages to this person."""
    doc = await db.messages.find_one(
        {"_id": message_id, "userId": user_id, "role": "assistant"}
    )
    return Message.model_validate(doc) if doc else None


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


async def last_message_with_draft(db: AsyncDatabase, user_id: str) -> Message | None:
    """The last message that showed the user a draft."""
    doc = await db.messages.find_one(
        {"userId": user_id, "role": "assistant", "planId": {"$exists": True}},
        sort=[("createdAt", -1)],
    )
    return Message.model_validate(doc) if doc else None


async def was_shown(db: AsyncDatabase, user_id: str, plan_id: str) -> bool:
    """Whether a message has shown them this draft."""
    return await db.messages.find_one({"userId": user_id, "planId": plan_id}) is not None


async def has_written_since(db: AsyncDatabase, user_id: str, time: datetime) -> bool:
    found = await db.messages.find_one(
        {"userId": user_id, "role": "user", "createdAt": {"$gt": time}}
    )
    return found is not None


async def delete_message(db: AsyncDatabase, user_id: str, message_id: str) -> None:
    await db.messages.delete_one({"_id": message_id, "userId": user_id})
