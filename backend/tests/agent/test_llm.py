import json

import httpx
import pytest

from app.agent import llm

GOOD = {"choices": [{"finish_reason": "stop", "message": {"content": "hi"}}]}


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "https://openrouter.ai/api/v1")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    async def no_wait(_):
        pass

    monkeypatch.setattr(llm.asyncio, "sleep", no_wait)


def answering(*responses):
    """A pretend service that gives these responses in turn."""
    seen, queue = [], list(responses)

    def handle(request):
        seen.append(request)
        return queue.pop(0)

    return httpx.MockTransport(handle), seen


async def test_sends_what_openrouter_expects():
    transport, seen = answering(httpx.Response(200, json=GOOD))
    message = await llm.call_model([], [], transport=transport)
    assert message == {"content": "hi"}
    body = json.loads(seen[0].content)
    assert str(seen[0].url) == "https://openrouter.ai/api/v1/chat/completions"
    assert body["model"] == "test-model"
    assert body["provider"]["data_collection"] == "deny"


async def test_retries_when_busy_or_failed_midway():
    transport, seen = answering(
        httpx.Response(429),
        httpx.Response(200, json={"error": {"message": "provider down"}}),
        httpx.Response(200, json=GOOD),
    )
    assert await llm.call_model([], [], transport=transport) == {"content": "hi"}
    assert len(seen) == 3


async def test_a_bad_key_fails_at_once():
    transport, seen = answering(httpx.Response(401, text="bad key"))
    with pytest.raises(llm.ModelError, match="401"):
        await llm.call_model([], [], transport=transport)
    assert len(seen) == 1
