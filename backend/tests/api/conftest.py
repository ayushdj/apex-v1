import httpx
import pytest

from app import database
from app.api.dependencies import get_db
from app.api.main import app


@pytest.fixture
async def people(db):
    """Two signed-in people, each with their own connection."""
    app.dependency_overrides[get_db] = lambda: db
    clients = []
    for name in ("me", "other"):
        user = await database.sign_in_with_google(db, name, f"{name}@example.com", name)
        await database.set_ai_consent(db, user.id, True)
        token = await database.create_login(db, user.id, days=1)
        client = httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app),
            base_url="http://test",
            headers={"Authorization": f"Bearer {token}"},
        )
        client.user_id = user.id
        clients.append(client)
    yield clients
    for client in clients:
        await client.aclose()
    app.dependency_overrides.clear()
