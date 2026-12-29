"""Reading and saving. Every function takes the user's ID, so one person's data
can't be reached through another's."""

from .connection import connect, ensure_indexes
from .errors import NotAllowed
from .logins import create_login, delete_login, get_login
from .logs import check_off, get_logs, uncheck
from .messages import add_message, delete_message, recent_messages
from .plans import (
    get_active_plan,
    get_current_plans,
    get_plans,
    get_shown_draft,
    propose_plan,
    save_plan,
)
from .profiles import get_profile, set_timezone, update_profile
from .users import get_user, sign_in_with_google

__all__ = [
    "NotAllowed",
    "add_message",
    "check_off",
    "connect",
    "create_login",
    "delete_login",
    "delete_message",
    "ensure_indexes",
    "get_active_plan",
    "get_current_plans",
    "get_login",
    "get_logs",
    "get_plans",
    "get_profile",
    "get_shown_draft",
    "get_user",
    "propose_plan",
    "recent_messages",
    "save_plan",
    "set_timezone",
    "sign_in_with_google",
    "uncheck",
    "update_profile",
]
