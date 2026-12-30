"""What endpoints need from outside: the database, the model and the user."""

from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.asynchronous.database import AsyncDatabase

from ..agents.llm import CallModel, call_model
from ..services.auth import signed_in_user_id
from ..services.errors import SignInNeeded

_bearer = HTTPBearer(auto_error=False, description="The token from POST /auth/google")


def get_db(request: Request) -> AsyncDatabase:
    return request.app.state.db


def get_model() -> CallModel:
    return call_model


Db = Annotated[AsyncDatabase, Depends(get_db)]
ChatModel = Annotated[CallModel, Depends(get_model)]


def get_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> str:
    if not credentials:
        raise SignInNeeded
    return credentials.credentials


Token = Annotated[str, Depends(get_token)]


async def get_user_id(db: Db, token: Token) -> str:
    """Who is asking. Endpoints must take the user from here, never from the request."""
    return await signed_in_user_id(db, token)


UserId = Annotated[str, Depends(get_user_id)]
