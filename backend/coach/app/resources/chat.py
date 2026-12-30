"""/chat: chatting with the coach."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import AwareDatetime, Field

from ..models import Plan
from ..models.common import Model, Text, Timezone
from ..services import chat as service
from .dependencies import ChatModel, Db, UserId

router = APIRouter()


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
    found = await service.get_history(db, user_id, before)
    return ChatHistory(
        messages=[
            ChatMessage(
                id=m.id,
                role=m.role,
                text=m.text,
                plan=found.plans.get(m.plan_id),
                created_at=m.created_at,
            )
            for m in found.messages
        ],
        has_more=found.has_more,
        answering=found.answering,
    )


@router.post("/chat")
async def chat(body: ChatRequest, db: Db, model: ChatModel, user_id: UserId) -> ChatReply:
    """Sends the coach a message and returns its answer.

    Send only the new message: the server keeps the history. The first message
    starts the chat. Answers can take up to a minute.
    """
    reply = await service.send(db, user_id, body.text, body.timezone, model)
    return ChatReply(text=reply.text, draft=reply.draft, saved=reply.saved)
