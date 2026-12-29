"""Signing in and out."""

import logging

from fastapi import APIRouter, HTTPException
from pydantic import Field

from .. import database
from ..config import whole_number
from ..models.common import Model, Text
from .dependencies import SIGN_IN, Db, Token, UserId
from .google import GoogleUnavailable, InvalidGoogleToken, verify_google_token

log = logging.getLogger("uvicorn.error")
router = APIRouter()


class GoogleSignIn(Model):
    id_token: Text = Field(max_length=5000, description="The ID token from Google")


class Me(Model):
    name: str
    email: str


class SignedIn(Me):
    token: str = Field(description="Send this as `Authorization: Bearer <token>`")


@router.post("/auth/google")
async def sign_in(body: GoogleSignIn, db: Db) -> SignedIn:
    """Signs in with Google, creating an account the first time."""
    try:
        account = await verify_google_token(body.id_token)
    except InvalidGoogleToken as error:
        log.warning("Rejected a Google sign-in: %s", type(error.__cause__ or error).__name__)
        raise HTTPException(401, "Google sign-in didn't work. Please try again.")
    except GoogleUnavailable as error:
        log.error("Google can't be reached: %s", error)
        raise HTTPException(503, "Google can't be reached right now. Please try again.")
    user = await database.sign_in_with_google(db, account.id, account.email, account.name)
    token = await database.create_login(db, user.id, whole_number("SIGN_IN_DAYS"))
    return SignedIn(token=token, name=user.name, email=user.email)


@router.post("/auth/sign-out", status_code=204)
async def sign_out(db: Db, token: Token) -> None:
    """Signs out this device only. Its token stops working right away."""
    await database.delete_login(db, token)


@router.get("/me")
async def me(db: Db, user_id: UserId) -> Me:
    """Who is signed in."""
    user = await database.get_user(db, user_id)
    if not user:
        raise HTTPException(401, SIGN_IN)
    return Me(name=user.name, email=user.email)
