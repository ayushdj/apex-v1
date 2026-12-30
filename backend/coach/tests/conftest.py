import os
from uuid import uuid4

import pytest
from pymongo import AsyncMongoClient

from app import config
from app.repositories import ensure_indexes

SETTINGS = {
    "CONTACT_EMAIL": "help@example.com",
    "DAILY_MESSAGES": "30",
    "MONTHLY_BUDGET_USD": "30",
    "SIGN_IN_DAYS": "30",
}


@pytest.fixture(autouse=True)
def settings_for_tests(monkeypatch):
    """The same everywhere, whatever is in backend/coach/.env."""
    monkeypatch.setattr(config, "_load", lambda: None)
    for name, value in SETTINGS.items():
        monkeypatch.setenv(name, value)


@pytest.fixture
async def db():
    # Set by scripts/with-temp-db.sh. Never read from .env, so tests can't touch real data.
    client = AsyncMongoClient(os.environ["TEMP_MONGODB_URI"], tz_aware=True)
    database = client[f"test_{uuid4().hex}"]
    await ensure_indexes(database)
    yield database
    await client.drop_database(database.name)
    await client.close()
