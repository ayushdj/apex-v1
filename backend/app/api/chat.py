"""Chatting with the coach."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import AwareDatetime, Field

from .. import database
from ..agent import respond
from ..models import Plan
from ..models.common import Model, Text, Timezone
from .dependencies import ChatModel, Db, UserId

router = APIRouter()

PAGE = 30  # messages sent at a time

# Users whose last message is still being answered. This works for one server
# process; running several would need this in the database.
_answering: set[str] = set()


class ChatRequest(Model):
    text: Text = Field(max_length=4000, examples=["I dance on Tuesdays. Plan my week."])
    timezone: Timezone = Field(examples=["America/New_York"])


class ChatReply(Model):
    text: str
    draft: Plan | None = None  # a new draft, to show with the text
    saved: Plan | None = None  # a plan that was saved by this message


class ChatMessage(Model):
    id: str
    role: Literal["user", "assistant"]
    text: str
    plan: Plan | None = None  # the draft shown with this message, as it is now
    created_at: datetime


class ChatHistory(Model):
    messages: list[ChatMessage]  # oldest first
    has_more: bool  # there are older ones
    answering: bool  # the coach is still working on the last message


@router.get("/chat")
async def history(
    db: Db,
    user_id: UserId,
    before: Annotated[
        AwareDatetime | None, Query(description="`createdAt` of the oldest message you have")
    ] = None,
) -> ChatHistory:
    """The latest messages, or the ones before a time."""
    answering = user_id in _answering  # first, so a reply that lands now isn't missed
    found = await database.recent_messages(db, user_id, PAGE + 1, before)
    messages = found[-PAGE:]
    drafts = await database.get_plans(db, user_id, [m.plan_id for m in messages if m.plan_id])
    return ChatHistory(
        messages=[
            ChatMessage(
                id=m.id,
                role=m.role,
                text=m.text,
                plan=drafts.get(m.plan_id),
                created_at=m.created_at,
            )
            for m in messages
        ],
        has_more=len(found) > PAGE,
        answering=answering,
    )


@router.post("/chat")
async def chat(body: ChatRequest, db: Db, model: ChatModel, user_id: UserId) -> ChatReply:
    """Sends the coach a message and returns its answer.

    Send only the new message: the server keeps the history. The first message
    starts the chat. Answers can take up to a minute.
    """
    if user_id in _answering:
        raise HTTPException(409, "The coach is still answering your last message.")
    _answering.add(user_id)
    try:
        reply = await respond(db, user_id, body.text, body.timezone, model)
    finally:
        _answering.discard(user_id)
    return ChatReply(text=reply.text, draft=reply.draft, saved=reply.saved)
