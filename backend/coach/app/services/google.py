"""Checks that a sign-in really came from Google, and was meant for this app."""

import asyncio
from dataclasses import dataclass

from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport.requests import Request
from google.oauth2.id_token import verify_oauth2_token

from ..config import setting


class InvalidGoogleToken(Exception):
    """The token is forged, expired, incomplete or made for another app."""


class GoogleUnavailable(Exception):
    """Google's public keys couldn't be fetched, so nothing could be checked."""


@dataclass
class GoogleAccount:
    id: str  # never changes, unlike the email address
    email: str
    name: str


def client_ids() -> list[str]:
    """The app's IDs at Google. Web, iOS and Android each have their own."""
    ids = [i.strip() for i in setting("GOOGLE_CLIENT_IDS").split(",") if i.strip()]
    if not ids:
        raise RuntimeError("GOOGLE_CLIENT_IDS has no IDs. See backend/coach/.env.example")
    return ids


async def verify_google_token(token: str) -> GoogleAccount:
    try:
        # Checks the signature, expiry, issuer and client ID. It makes a blocking
        # request to Google, so it runs outside the event loop.
        claims = await asyncio.to_thread(
            verify_oauth2_token, token, Request(), client_ids(), clock_skew_in_seconds=10
        )
    except TransportError as error:
        raise GoogleUnavailable(str(error)) from error
    except (GoogleAuthError, ValueError) as error:
        raise InvalidGoogleToken(str(error)) from error
    if not claims.get("sub") or not claims.get("email"):
        raise InvalidGoogleToken("The token has no user ID or email.")
    return GoogleAccount(claims["sub"], claims["email"], claims.get("name", ""))
