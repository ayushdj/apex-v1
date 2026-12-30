"""/privacy: the privacy policy, which anyone can read."""

from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from ..services.privacy import privacy_page

router = APIRouter()


@router.get("/privacy", response_class=HTMLResponse)
async def privacy() -> str:
    return privacy_page()
