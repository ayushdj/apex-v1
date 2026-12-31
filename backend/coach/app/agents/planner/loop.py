"""The agent: the model picks tools, the backend runs them, and this repeats
until the model answers the user."""

import asyncio
import json
import logging
from datetime import date, timedelta

from pymongo.asynchronous.database import AsyncDatabase

from ... import repositories
from ...models import local_now
from ...services.messages import add_message
from ..llm import CallModel, ModelError, call_model
from .context import HISTORY, WEEKLY, instructions
from .run_tool import Reply, run_tool
from .tools import TOOLS

log = logging.getLogger(__name__)

# What one message from the user may use.
MAX_MODEL_CALLS = 8
MAX_SECONDS = 180


async def _talk(
    db: AsyncDatabase,
    user_id: str,
    timezone: str,
    messages: list[dict],
    model: CallModel,
    only_week: date | None = None,
) -> Reply:
    """Runs the model and its tools until it answers. Raises ModelError if the model
    fails before anything was drafted or saved. For `only_week`, see `run_tool`."""
    tools = [t for t in TOOLS if not only_week or t["function"]["name"] == "propose_plan"]
    reply = Reply(text="")
    deadline = asyncio.get_running_loop().time() + MAX_SECONDS
    for turn in range(MAX_MODEL_CALLS):
        # On the last call, tools are off so that the model has to answer.
        try:
            async with asyncio.timeout_at(deadline):
                answer = await model(messages, tools, turn < MAX_MODEL_CALLS - 1)
        except (ModelError, TimeoutError) as error:
            if reply.draft or reply.saved:
                log.warning("Model failed after its tools ran: %s", error)
                break  # the user still gets the plan, with a standard reply
            if isinstance(error, TimeoutError):
                raise ModelError(f"no answer after {MAX_SECONDS} seconds") from error
            raise
        await repositories.add_spending(db, answer.get("cost") or 0)
        calls = answer.get("tool_calls") or []
        if not calls or turn == MAX_MODEL_CALLS - 1:
            reply.text = (answer.get("content") or "").strip()
            break
        # Reasoning models need their own reasoning back between tool calls.
        kept = ("role", "content", "tool_calls", "reasoning_details")
        messages.append({k: answer[k] for k in kept if k in answer})
        for call in calls:
            result = await run_tool(db, user_id, timezone, call, reply, only_week)
            log.info(
                "%s: %s",
                call["function"]["name"],
                result.get("problems")
                or result.get("error")
                or result.get("check")
                or "ok",
            )
            messages.append(
                {
                    "role": "tool",
                    "tool_call_id": call["id"],
                    "content": json.dumps(result),
                }
            )
    return reply


async def _history(db: AsyncDatabase, user_id: str) -> list[dict]:
    recent = await repositories.recent_messages(db, user_id, HISTORY)
    return [{"role": m.role, "content": m.text} for m in recent]


async def respond(
    db: AsyncDatabase,
    user_id: str,
    text: str,
    timezone: str,
    model: CallModel = call_model,
) -> Reply:
    """Handles one message from the user. If the model fails before anything was
    drafted or saved, the message is forgotten, so that it can be sent again."""
    sent = await add_message(db, user_id, "user", text)
    messages = [
        {"role": "system", "content": await instructions(db, user_id, timezone)},
        *await _history(db, user_id),
    ]
    try:
        reply = await _talk(db, user_id, timezone, messages, model)
    except ModelError:
        await repositories.delete_message(db, user_id, sent.id)
        raise

    if not reply.text:
        if reply.draft:
            reply.text = "Here's a draft. Shall I save it, or change something?"
        elif reply.saved:
            reply.text = "Your plan is saved."
        else:
            reply.text = "Sorry, I couldn't finish that. Could you try again?"

    # Recording the draft here is what lets the user approve it next time.
    await add_message(
        db, user_id, "assistant", reply.text, reply.draft.id if reply.draft else None
    )
    return reply


async def draft_next_week(
    db: AsyncDatabase, user_id: str, timezone: str, model: CallModel = call_model
) -> Reply:
    """Drafts next week without being asked, and adds it to the chat. The person isn't
    there, so nothing else can change. Raises ModelError if there is no draft."""
    today = local_now(timezone).date()
    week = today + timedelta(days=7 - today.weekday())
    messages = [
        {"role": "system", "content": await instructions(db, user_id, timezone, can_ask=False)},
        *await _history(db, user_id),
        # Models expect to answer someone. This isn't kept in the chat.
        {"role": "user", "content": WEEKLY.replace("{week}", str(week))},
    ]
    reply = await _talk(db, user_id, timezone, messages, model, only_week=week)
    if not reply.draft:
        raise ModelError("it didn't draft a week")
    reply.text = reply.text or (
        "Here's a plan for next week. How did this week feel? Save it, or tell me what "
        "to change."
    )
    await add_message(db, user_id, "assistant", reply.text, reply.draft.id)
    return reply
