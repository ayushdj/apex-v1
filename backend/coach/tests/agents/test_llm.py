import json

import httpx
import pytest

from app.agents import llm

GOOD = {
    "choices": [{"finish_reason": "stop", "message": {"content": "hi"}}],
    "usage": {"cost": 0.002},
}


@pytest.fixture(autouse=True)
def settings(monkeypatch):
    monkeypatch.setenv("LLM_BASE_URL", "https://openrouter.ai/api/v1")
    monkeypatch.setenv("LLM_MODEL", "test-model")
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-key")

    waits = []

    async def no_wait(seconds):
        waits.append(seconds)

    monkeypatch.setattr(llm.asyncio, "sleep", no_wait)
    return waits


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
    assert message == {"content": "hi", "cost": 0.002}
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
    answer = await llm.call_model([], [], transport=transport)
    assert answer["content"] == "hi"
    assert len(seen) == 3


async def test_a_bad_key_fails_at_once():
    transport, seen = answering(httpx.Response(401, text="bad key"))
    with pytest.raises(llm.ModelError, match="401"):
        await llm.call_model([], [], transport=transport)
    assert len(seen) == 1


async def test_waits_when_many_people_chat_at_once(settings):
    reason = {"error": {"metadata": {"limit_source": "openrouter_in_flight_budget"}}}
    transport, _ = answering(
        httpx.Response(402, json=reason, headers={"Retry-After": "3"}),
        httpx.Response(402, json=reason, headers={"Retry-After": "600"}),
        httpx.Response(200, json=GOOD),
    )
    assert (await llm.call_model([], [], transport=transport))["content"] == "hi"
    assert settings == [3, llm.MAX_WAIT_SECONDS]


async def test_no_credit_left_fails_at_once():
    transport, seen = answering(httpx.Response(402, text="Insufficient credits"))
    with pytest.raises(llm.ModelError, match="402"):
        await llm.call_model([], [], transport=transport)
    assert len(seen) == 1


async def test_a_service_that_gives_no_cost():
    transport, _ = answering(httpx.Response(200, json={"choices": GOOD["choices"]}))
    assert (await llm.call_model([], [], transport=transport))["cost"] is None
