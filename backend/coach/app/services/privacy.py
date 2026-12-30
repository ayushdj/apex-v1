"""The privacy policy, filled in from the settings."""

from html import escape
from pathlib import Path

from ..config import contact_email, whole_number

PAGE = (Path(__file__).parent / "privacy.html").read_text()


def privacy_page() -> str:
    days = str(whole_number("SIGN_IN_DAYS"))
    return PAGE.replace("{{contact}}", escape(contact_email())).replace("{{days}}", days)
