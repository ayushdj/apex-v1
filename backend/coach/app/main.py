"""Creates the web server the phone app talks to. Start it with scripts/serve.sh."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from .config import contact_email, setting, whole_number
from .repositories import connect, ensure_indexes
from .resources import auth, chat, checks, me, plans, privacy, reports
from .resources.errors import add_error_handlers
from .services.google import client_ids


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    # Stop now, rather than partway through someone's first chat.
    for name in ("OPENROUTER_API_KEY", "LLM_BASE_URL", "LLM_MODEL"):
        setting(name)
    for name in ("SIGN_IN_DAYS", "DAILY_MESSAGES", "MONTHLY_BUDGET_USD"):
        whole_number(name)
    client_ids()
    contact_email()
    app.state.db = connect()
    try:
        await ensure_indexes(app.state.db)
        yield
    finally:
        await app.state.db.client.close()


app = FastAPI(title="Apex", lifespan=lifespan)
for path in (auth, me, chat, reports, plans, checks, privacy):
    app.include_router(path.router)
add_error_handlers(app)


@app.get("/health")
async def health() -> dict:
    return {"ok": True}
