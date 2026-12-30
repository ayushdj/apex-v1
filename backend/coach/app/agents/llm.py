"""Talks to the model. Works with any service that offers OpenAI's chat API."""

import asyncio
import logging
from collections.abc import Awaitable, Callable

import httpx

from ..config import setting

log = logging.getLogger(__name__)

ATTEMPTS = 3
TIMEOUT_SECONDS = 90
MAX_WAIT_SECONDS = 10  # before trying again
MAX_TOKENS = 8000  # per answer, including its reasoning. A full week needs about 1,800.

CallModel = Callable[[list[dict], list[dict], bool], Awaitable[dict]]


class ModelError(Exception):
    """The model couldn't be reached or didn't give a usable answer."""


async def call_model(
    messages: list[dict],
    tools: list[dict],
    allow_tools: bool = True,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict:
    """Returns the model's next message, which may ask for tools, and its `cost` in
    dollars if the service gives one."""
    url = setting("LLM_BASE_URL").rstrip("/")
    body = {
        "model": setting("LLM_MODEL"),
        "messages": messages,
        "tools": tools,
        "tool_choice": "auto" if allow_tools else "none",
        "max_tokens": MAX_TOKENS,
        "temperature": 0.3,  # follow instructions rather than improvise
    }
    if "openrouter.ai" in url:
        # Use only providers that support tools and don't keep the chats.
        body["provider"] = {"require_parameters": True, "data_collection": "deny"}

    problem, wait = "", 0.0
    async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS, transport=transport) as http:
        for attempt in range(ATTEMPTS):
            if attempt:
                await asyncio.sleep(wait or 2**attempt)
                wait = 0.0
            try:
                res = await http.post(
                    f"{url}/chat/completions",
                    json=body,
                    headers={"Authorization": f"Bearer {setting('OPENROUTER_API_KEY')}"},
                )
            except httpx.HTTPError as error:
                problem = f"couldn't reach the model ({type(error).__name__})"
                continue
            # OpenRouter sets money aside for each call that is still running, so a
            # low balance makes it refuse calls until others finish.
            crowded = res.status_code == 402 and "in_flight" in res.text
            if crowded or res.status_code == 429 or res.status_code >= 500:
                asked = res.headers.get("Retry-After", "")
                wait = min(float(asked), MAX_WAIT_SECONDS) if asked.isdecimal() else 0.0
                problem = (
                    f"the model service is busy or failing "
                    f"(error {res.status_code}): {res.text[:300]}"
                )
                continue
            if res.status_code != 200:
                raise ModelError(
                    f"the model service refused the request "
                    f"(error {res.status_code}): {res.text[:300]}"
                )
            # OpenRouter can report a failure inside a successful response.
            try:
                data = res.json()
                choice = data["choices"][0]
                if choice.get("finish_reason") != "error":
                    usage = data.get("usage") or {}
                    log.info(
                        "used %s tokens in, %s out, $%s",
                        usage.get("prompt_tokens"),
                        usage.get("completion_tokens"),
                        usage.get("cost"),
                    )
                    return choice["message"] | {"cost": usage.get("cost")}
                problem = "the model failed partway through"
            except (ValueError, KeyError, IndexError):
                problem = f"unexpected answer from the model service: {res.text[:300]}"
    raise ModelError(problem)
