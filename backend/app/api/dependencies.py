"""What endpoints need from outside: the database, the model and the user."""

from typing import Annotated

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.asynchronous.database import AsyncDatabase

from .. import database
from ..agent.llm import call_model
from ..agent.loop import CallModel

SIGN_IN = "Please sign in."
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
        raise HTTPException(401, SIGN_IN)
    return credentials.credentials


Token = Annotated[str, Depends(get_token)]


async def get_user_id(db: Db, token: Token) -> str:
    """Who is asking. Endpoints must take the user from here, never from the request."""
    if login := await database.get_login(db, token):
        return login.user_id
    raise HTTPException(401, SIGN_IN)


UserId = Annotated[str, Depends(get_user_id)]
