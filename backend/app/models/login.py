from datetime import datetime

from pydantic import Field

from .common import Document, now


class Login(Document):
    """One signed-in device. The ID is a hash of the device's token, so the database
    never holds anything that could be used to sign in."""

    user_id: str
    created_at: datetime = Field(default_factory=now)
    expires_at: datetime
