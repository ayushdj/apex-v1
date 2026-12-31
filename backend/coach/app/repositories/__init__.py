"""Reading from and writing to MongoDB, one file per collection. The rules about what
is allowed are in `services`.

Every function about a person takes their ID, so one person's data can't be reached
through another's."""

from .active_counts import recent_active_counts, set_active_count
from .answering import claim_answer, end_claim, is_answering, renew_claim
from .connection import connect, ensure_indexes
from .logins import add_login, delete_login, get_login
from .logs import add_log, delete_log, get_logs
from .messages import (
    add_message,
    delete_message,
    get_answer,
    has_written_since,
    last_message_with_draft,
    nth_latest_sent,
    recent_messages,
    was_shown,
)
from .plans import (
    activate,
    add_draft,
    get_active_plan,
    get_active_plan_with_session,
    get_active_plans_from,
    get_newest_version,
    get_plan,
    get_plans,
    get_saved_versions,
    people_with_active_plan,
)
from .profiles import get_profile, set_timezone, update_profile
from .reports import add_report, recent_reports
from .spending import add_spending, spent_this_month
from .users import (
    count_active,
    delete_account,
    get_or_create_google_user,
    get_user,
    set_ai_consent,
    set_last_active,
    set_weekly_plans,
    start_weekly_try,
)

__all__ = [
    "activate",
    "add_draft",
    "add_log",
    "add_login",
    "add_message",
    "add_report",
    "add_spending",
    "claim_answer",
    "connect",
    "count_active",
    "delete_account",
    "delete_log",
    "delete_login",
    "delete_message",
    "end_claim",
    "ensure_indexes",
    "get_active_plan",
    "get_active_plan_with_session",
    "get_active_plans_from",
    "get_answer",
    "get_login",
    "get_logs",
    "get_newest_version",
    "get_or_create_google_user",
    "get_plan",
    "get_plans",
    "get_profile",
    "get_saved_versions",
    "get_user",
    "has_written_since",
    "is_answering",
    "last_message_with_draft",
    "nth_latest_sent",
    "people_with_active_plan",
    "recent_messages",
    "recent_active_counts",
    "recent_reports",
    "renew_claim",
    "set_active_count",
    "set_ai_consent",
    "set_last_active",
    "set_timezone",
    "set_weekly_plans",
    "spent_this_month",
    "start_weekly_try",
    "update_profile",
    "was_shown",
]
