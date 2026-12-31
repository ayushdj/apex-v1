"""Safety checks on a drafted week. The prompt asks for these too, but models
don't always follow instructions."""

from datetime import date, timedelta

from ...models import WEEKDAYS, Profile, WeekPlan
from ...models.profile import Weight
from ...services.progress import Progress, exercise_key

HARD_ON_LEGS = {"dance", "sports", "hiit"}
# Sessions that need free time set aside. Walking and mobility fit in anywhere.
WORKOUTS = {"strength", "cardio", "hiit", "yoga", "pilates"}
# The most a weight may go up at once: this much, or 10% if that is more.
STEP = {"lb": 5.0, "kg": 2.5}
IN_LB = {"lb": 1.0, "kg": 2.20462}
LONG_BREAK = 14  # days without a tick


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


def _weights(week: WeekPlan):
    """Every planned weight, as the exercise's name, its key and the weight."""
    for day in week.days:
        for session in day.sessions:
            for e in session.exercises:
                if e.weight:
                    yield e.name, exercise_key(e.name), e.weight


def _convert(weight: Weight, unit: str) -> float:
    return weight.value * IN_LB[weight.unit] / IN_LB[unit]


def find_jumps(
    week: WeekPlan, profile: Profile, progress: Progress, given: set[tuple[float, str]]
) -> list[str]:
    """Weights that go up too fast, unless the user gave the number. `given` holds
    the weights in their messages."""
    known = {
        (exercise_key(x.exercise), x.weight.value, x.weight.unit)
        for x in profile.current_lifts
        if x.weight
    }
    problems = {}
    for name, key, weight in _weights(week):
        lift = progress.lifts.get(key)
        # What they did counts more than what was planned.
        last = lift and ((lift.done or lift.left).weight)
        number = (weight.value, weight.unit)
        if not last or number in given or (key, *number) in known:
            continue
        base = _convert(last, weight.unit)
        most = max(base * 1.1, base + STEP[weight.unit])
        if weight.value > most + 0.01:
            problems[key] = (
                f"{name} goes from {last.value:g} {last.unit} to {weight.value:g} "
                f"{weight.unit}. That is too big a jump. The most is {most:.4g} {weight.unit}."
            )
    return list(problems.values())


def find_raises(week: WeekPlan, progress: Progress) -> list[str]:
    """Weights above the last ones, for when nobody has said how those felt."""
    problems = {}
    for name, key, weight in _weights(week):
        lift = progress.lifts.get(key)
        last = [e.weight for e in (lift.done, lift.left) if e and e.weight] if lift else []
        if last and weight.value > max(_convert(w, weight.unit) for w in last) + 0.01:
            problems[key] = (
                f"{name} goes up, but they haven't said how this week felt. Repeat the "
                "last weight."
            )
    return list(problems.values())


def find_early_raises(week: WeekPlan, progress: Progress, today: date) -> list[str]:
    """Weights that go up though the ticks don't support it. The user may have said
    they did the work, so the draft is allowed, but the agent is told to check."""
    surprises = {}
    away = (today - progress.last_day).days if progress.last_day else 0
    for name, key, weight in _weights(week):
        lift = progress.lifts.get(key)
        if not lift:
            continue
        left = lift.left and lift.left.weight
        if left and weight.value > _convert(left, weight.unit) + 0.01:
            surprises[key] = f"{name} goes up, but it wasn't ticked last time."
        done = lift.done and lift.done.weight
        if away >= LONG_BREAK and done and weight.value >= _convert(done, weight.unit) - 0.01:
            surprises[key] = f"{name} isn't lighter, though their last tick was {away} days ago."
    return list(surprises.values())
