"""The server refuses to start when a setting is missing or wrong."""

import pytest

from app import config
from app.main import app

SETTINGS = {
    "OPENROUTER_API_KEY": "key",
    "LLM_BASE_URL": "http://model",
    "LLM_MODEL": "model",
    "SIGN_IN_DAYS": "30",
    "GOOGLE_CLIENT_IDS": "web-app",
    "CONTACT_EMAIL": "help@example.com",
    "DAILY_MESSAGES": "40",
    "MONTHLY_BUDGET_USD": "20",
}


@pytest.mark.parametrize(
    "name, value", [*((name, "") for name in [*SETTINGS, "MONGODB_URI"]), ("SIGN_IN_DAYS", "0"), ("CONTACT_EMAIL", "nobody"), ("MONTHLY_BUDGET_USD", "-5")]
)
async def test_bad_settings_stop_the_server(monkeypatch, name, value):
    monkeypatch.setattr(config, "_load", lambda: None)  # leaves backend/coach/.env out of it
    for key, good in (SETTINGS | {"MONGODB_URI": "", name: value}).items():
        monkeypatch.setenv(key, good)
    with pytest.raises(RuntimeError, match=name):
        async with app.router.lifespan_context(app):
            pass
