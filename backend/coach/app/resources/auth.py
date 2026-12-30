"""/auth: signing in and out."""

from fastapi import APIRouter
from pydantic import Field

from ..models.common import Model, Text
from ..services import auth as service
from .dependencies import Db, Token

router = APIRouter()


class GoogleSignIn(Model):
    id_token: Text = Field(max_length=5000, description="The ID token from Google")


class SignedIn(Model):
    name: str
    email: str
    token: str = Field(description="Send this as `Authorization: Bearer <token>`")


@router.post("/auth/google")
async def sign_in(body: GoogleSignIn, db: Db) -> SignedIn:
    """Signs in with Google, creating an account the first time."""
    user, token = await service.sign_in_with_google(db, body.id_token)
    return SignedIn(token=token, name=user.name, email=user.email)


@router.post("/auth/sign-out", status_code=204)
async def sign_out(db: Db, token: Token) -> None:
    """Signs out this device only. Its token stops working right away."""
    await service.sign_out(db, token)
