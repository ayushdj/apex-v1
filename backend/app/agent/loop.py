"""The agent: the model picks tools, the backend runs them, and this repeats
until the model answers the user."""

import asyncio
import json
import logging
from collections.abc import Awaitable, Callable

from pymongo.asynchronous.database import AsyncDatabase

from .. import database
from .context import HISTORY, instructions
from .llm import ModelError, call_model
from .run_tool import Reply, run_tool
from .tools import TOOLS

log = logging.getLogger(__name__)

# What one message from the user may use.
MAX_MODEL_CALLS = 8
MAX_SECONDS = 180

CallModel = Callable[[list[dict], list[dict], bool], Awaitable[dict]]


async def respond(
    db: AsyncDatabase,
    user_id: str,
    text: str,
    timezone: str,
    model: CallModel = call_model,
) -> Reply:
    """Handles one message from the user. If the model fails before anything was
    drafted or saved, the message is forgotten, so that it can be sent again."""
    sent = await database.add_message(db, user_id, "user", text)
    messages = [
        {"role": "system", "content": await instructions(db, user_id, timezone)}
    ]
    for m in await database.recent_messages(db, user_id, HISTORY):
        messages.append({"role": m.role, "content": m.text})

    reply = Reply(text="")
    deadline = asyncio.get_running_loop().time() + MAX_SECONDS
    for turn in range(MAX_MODEL_CALLS):
        # On the last call, tools are off so that the model has to answer.
        try:
            async with asyncio.timeout_at(deadline):
                answer = await model(messages, TOOLS, turn < MAX_MODEL_CALLS - 1)
        except (ModelError, TimeoutError) as error:
            if reply.draft or reply.saved:
                log.warning("Model failed after its tools ran: %s", error)
                break  # the user still gets the plan, with a standard reply
            await database.delete_message(db, user_id, sent.id)
            if isinstance(error, TimeoutError):
                raise ModelError(f"no answer after {MAX_SECONDS} seconds") from error
            raise
        await database.add_spending(db, answer.get("cost") or 0)
        calls = answer.get("tool_calls") or []
        if not calls or turn == MAX_MODEL_CALLS - 1:
            reply.text = (answer.get("content") or "").strip()
            break
        # Reasoning models need their own reasoning back between tool calls.
        kept = ("role", "content", "tool_calls", "reasoning_details")
        messages.append({k: answer[k] for k in kept if k in answer})
        for call in calls:
            result = await run_tool(db, user_id, timezone, call, reply)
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

    if not reply.text:
        if reply.draft:
            reply.text = "Here's a draft. Shall I save it, or change something?"
        elif reply.saved:
            reply.text = "Your plan is saved."
        else:
            reply.text = "Sorry, I couldn't finish that. Could you try again?"

    # Recording the draft here is what lets the user approve it next time.
    await database.add_message(
        db, user_id, "assistant", reply.text, reply.draft.id if reply.draft else None
    )
    return reply
