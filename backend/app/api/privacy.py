"""The privacy policy, which anyone can read."""

from html import escape
from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from ..config import contact_email, whole_number

router = APIRouter()
PAGE = (Path(__file__).parent / "privacy.html").read_text()


@router.get("/privacy", response_class=HTMLResponse)
async def privacy() -> str:
    days = str(whole_number("SIGN_IN_DAYS"))
    return PAGE.replace("{{contact}}", escape(contact_email())).replace("{{days}}", days)
