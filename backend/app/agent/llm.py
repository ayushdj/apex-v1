"""Talks to the model. Works with any service that offers OpenAI's chat API."""

import asyncio

import httpx

from ..config import setting

ATTEMPTS = 3
TIMEOUT_SECONDS = 180


class ModelError(Exception):
    """The model couldn't be reached or didn't give a usable answer."""


async def call_model(
    messages: list[dict],
    tools: list[dict],
    allow_tools: bool = True,
    transport: httpx.AsyncBaseTransport | None = None,
) -> dict:
    """Returns the model's next message, which may ask for tools."""
    url = setting("LLM_BASE_URL").rstrip("/")
    body = {
        "model": setting("LLM_MODEL"),
        "messages": messages,
        "tools": tools,
        "tool_choice": "auto" if allow_tools else "none",
        "max_tokens": 16000,
        "temperature": 0.3,  # follow instructions rather than improvise
    }
    if "openrouter.ai" in url:
        # Use only providers that support tools and don't keep the chats.
        body["provider"] = {"require_parameters": True, "data_collection": "deny"}

    problem = ""
    async with httpx.AsyncClient(timeout=TIMEOUT_SECONDS, transport=transport) as http:
        for attempt in range(ATTEMPTS):
            if attempt:
                await asyncio.sleep(2**attempt)
            try:
                res = await http.post(
                    f"{url}/chat/completions",
                    json=body,
                    headers={"Authorization": f"Bearer {setting('OPENROUTER_API_KEY')}"},
                )
            except httpx.HTTPError as error:
                problem = f"couldn't reach the model ({type(error).__name__})"
                continue
            if res.status_code == 429 or res.status_code >= 500:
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
                    return choice["message"]
                problem = "the model failed partway through"
            except (ValueError, KeyError, IndexError):
                problem = f"unexpected answer from the model service: {res.text[:300]}"
    raise ModelError(problem)
