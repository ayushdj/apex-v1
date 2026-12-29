"""Whose last message is still being answered. This works for one server process;
running several would need this in the database."""

from collections.abc import Iterator
from contextlib import contextmanager

from fastapi import HTTPException

_answering: set[str] = set()


def is_answering(user_id: str) -> bool:
    return user_id in _answering


@contextmanager
def one_at_a_time(user_id: str) -> Iterator[None]:
    """Refuses while the coach is still answering this person."""
    if user_id in _answering:
        raise HTTPException(409, "The coach is still answering your last message.")
    _answering.add(user_id)
    try:
        yield
    finally:
        _answering.discard(user_id)
