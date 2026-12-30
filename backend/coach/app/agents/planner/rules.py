"""Safety checks on a drafted week. The prompt asks for these too, but models
don't always follow instructions."""

from datetime import date, timedelta

from ...models import WEEKDAYS, Profile, WeekPlan

HARD_ON_LEGS = {"dance", "sports", "hiit"}
# Sessions that need free time set aside. Walking and mobility fit in anywhere.
WORKOUTS = {"strength", "cardio", "hiit", "yoga", "pilates"}


def find_problems(week: WeekPlan, profile: Profile, today: date) -> list[str]:
    """What the agent must fix before the user sees the draft."""
    problems = []

    if week.week_start + timedelta(days=6) < today:
        problems.append("That week is already over. Plan this week or a later one.")

    if all(day.sessions for day in week.days):
        problems.append("There is no rest day. Leave at least one day with no sessions.")

    # Hard days come from the plan and from the user's usual week. The latter also
    # covers the Monday after this week.
    hard: dict[str, str] = {}  # weekday -> what makes it hard on the legs
    for activity in profile.activities:
        if activity.type in HARD_ON_LEGS:
            hard |= {day: activity.name for day in activity.days}
    planned = {
        WEEKDAYS[i]: s.title
        for i, day in enumerate(week.days)
        for s in day.sessions
        if s.type in HARD_ON_LEGS
    }
    for i, day in enumerate(week.days):
        tomorrow = WEEKDAYS[(i + 1) % 7]
        reason = hard.get(tomorrow) or (planned.get(tomorrow) if i < 6 else None)
        for s in day.sessions:
            heavy_legs = (
                s.type == "strength"
                and s.intensity == "high"
                and {"legs", "full body"} & set(s.focus)
            )
            if heavy_legs and reason:
                problems.append(
                    f"'{s.title}' on {WEEKDAYS[i]} is a heavy leg workout the day "
                    f"before {reason} on {tomorrow}. Move it or make it lighter."
                )
    return problems


def find_surprises(week: WeekPlan, profile: Profile) -> list[str]:
    """Differences from the user's usual week. They may have asked for these, so
    the draft is allowed, but the agent is told to check."""
    surprises = []
    busy = {d for a in profile.activities for d in a.days}
    free = {*profile.available_days, *busy}
    for name, day in zip(WEEKDAYS, week.days):
        types = {s.type for s in day.sessions}
        for activity in profile.activities:
            if name in activity.days and activity.type not in types:
                surprises.append(
                    f"They usually have {activity.name} on {name}, but the draft has "
                    f"no {activity.type} session then."
                )
        for kind in ("dance", "sports"):  # these happen on set days
            usual = {d for a in profile.activities if a.type == kind for d in a.days}
            if kind in types and usual and name not in usual:
                surprises.append(f"They don't usually have {kind} on {name}.")
        if profile.available_days and types & WORKOUTS and name not in free:
            surprises.append(f"They didn't say they are free on {name}.")
    return surprises
