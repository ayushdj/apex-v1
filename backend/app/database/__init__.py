"""Reading and saving. Every function takes the user's ID, so one person's data
can't be reached through another's."""

from .answering import claim_answer, end_claim, is_answering, renew_claim
from .connection import connect, ensure_indexes
from .errors import NotAllowed
from .logins import create_login, delete_login, get_login
from .logs import check_off, get_logs, uncheck
from .messages import add_message, delete_message, nth_latest_sent, recent_messages
from .plans import (
    get_active_plan,
    get_current_plans,
    get_plans,
    get_shown_draft,
    propose_plan,
    save_plan,
)
from .profiles import get_profile, set_timezone, update_profile
from .reports import add_report, recent_reports
from .spending import add_spending, spent_this_month
from .users import delete_account, get_user, set_ai_consent, sign_in_with_google

__all__ = [
    "NotAllowed",
    "add_message",
    "add_report",
    "add_spending",
    "check_off",
    "claim_answer",
    "connect",
    "create_login",
    "delete_account",
    "delete_login",
    "delete_message",
    "end_claim",
    "ensure_indexes",
    "get_active_plan",
    "get_current_plans",
    "get_login",
    "get_logs",
    "get_plans",
    "get_profile",
    "get_shown_draft",
    "get_user",
    "is_answering",
    "nth_latest_sent",
    "propose_plan",
    "recent_messages",
    "recent_reports",
    "renew_claim",
    "save_plan",
    "set_ai_consent",
    "set_timezone",
    "sign_in_with_google",
    "spent_this_month",
    "uncheck",
    "update_profile",
]
