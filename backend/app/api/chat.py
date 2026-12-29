"""Chatting with the coach."""

from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import AwareDatetime, Field

from .. import database
from ..agent import respond
from ..database import NotAllowed
from ..models import Plan, ReportReason
from ..models.common import Model, Text, Timezone
from .answering import one_at_a_time
from .dependencies import SIGN_IN, ChatModel, Db, UserId
from .limits import check_limits

router = APIRouter()

PAGE = 30  # messages sent at a time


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
    # First, so a reply that lands now isn't missed.
    answering = await database.is_answering(db, user_id)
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
    async with one_at_a_time(db, user_id):
        user = await database.get_user(db, user_id)
        if not user:
            raise HTTPException(401, SIGN_IN)
        if not user.ai_consent_at:
            raise HTTPException(403, "Allow AI coaching first, so Apex can answer you.")
        await check_limits(db, user_id)
        reply = await respond(db, user_id, body.text, body.timezone, model)
    return ChatReply(text=reply.text, draft=reply.draft, saved=reply.saved)


class BadAnswer(Model):
    message_id: str = Field(max_length=64)
    reason: ReportReason


@router.post("/reports", status_code=204)
async def report(body: BadAnswer, db: Db, user_id: UserId) -> None:
    """Reports one of the coach's answers, for whoever runs Apex to read."""
    try:
        await database.add_report(db, user_id, body.message_id, body.reason)
    except NotAllowed as error:
        raise HTTPException(404, str(error))
