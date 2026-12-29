import os
from uuid import uuid4

import pytest
from pymongo import AsyncMongoClient

from app.database import ensure_indexes


@pytest.fixture
async def db():
    # Set by scripts/with-temp-db.sh. Never read from .env, so tests can't touch real data.
    client = AsyncMongoClient(os.environ["TEMP_MONGODB_URI"], tz_aware=True)
    database = client[f"test_{uuid4().hex}"]
    await ensure_indexes(database)
    yield database
    await client.drop_database(database.name)
    await client.close()
