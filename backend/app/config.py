"""Settings come from the environment, or from backend/.env. None have defaults."""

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
        raise RuntimeError(f"{name} is not set. See backend/.env.example")
    return value


def whole_number(name: str) -> int:
    value = setting(name)
    if not value.isdecimal() or int(value) < 1:
        raise RuntimeError(f"{name} must be a whole number above 0, not '{value}'")
    return int(value)
