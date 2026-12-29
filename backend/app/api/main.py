"""The web server the phone app talks to. Start it with scripts/serve.sh."""

import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError

from ..agent import ModelError
from ..config import contact_email, setting, whole_number
from ..database import connect, ensure_indexes
from . import account, auth, chat, plans, privacy
from .google import client_ids

log = logging.getLogger("uvicorn.error")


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
app.include_router(auth.router)
app.include_router(account.router)
app.include_router(chat.router)
app.include_router(plans.router)
app.include_router(privacy.router)


# Details go to the server's log. The app only gets something it can show.


@app.exception_handler(ModelError)
async def model_failed(_: Request, error: ModelError) -> JSONResponse:
    log.error("Model failed: %s", error)
    return JSONResponse(
        {"detail": "The coach can't answer right now. Please try again."}, 502
    )


@app.exception_handler(PyMongoError)
async def database_failed(_: Request, error: PyMongoError) -> JSONResponse:
    log.error("Database failed: %s", error)
    return JSONResponse(
        {"detail": "Your data can't be reached right now. Please try again."}, 503
    )


@app.get("/health")
async def health() -> dict:
    return {"ok": True}
