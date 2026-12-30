"""Settings come from the environment, or from backend/coach/.env. None have defaults."""

import os
from functools import cache
from pathlib import Path

from dotenv import load_dotenv


@cache
def _load() -> None:
    load_dotenv(Path(__file__).resolve().parent.parent / ".env")


def setting(name: str) -> str:
    _load()
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f"{name} is not set. See backend/coach/.env.example")
    return value


def whole_number(name: str) -> int:
    value = setting(name)
    if not value.isdecimal() or int(value) < 1:
        raise RuntimeError(f"{name} must be a whole number above 0, not '{value}'")
    return int(value)


def contact_email() -> str:
    """Where users can write. It is shown in the app and the privacy policy."""
    value = setting("CONTACT_EMAIL")
    if "@" not in value:
        raise RuntimeError(f"CONTACT_EMAIL must be an email address, not '{value}'")
    return value
