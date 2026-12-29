"""Made-up data for tests."""

from datetime import date, timedelta


def week(summary="Strength around dance", squat_weight=40, start=date(2026, 12, 28)):
    days = [{"date": str(start + timedelta(days=i)), "sessions": []} for i in range(7)]
    days[0]["sessions"] = [
        {
            "type": "strength",
            "title": "Lower body",
            "minutes": 50,
            "intensity": "medium",
            "focus": ["legs"],
            "exercises": [
                {
                    "name": "Goblet squat",
                    "sets": 3,
                    "reps": 8,
                    "weight": {"value": squat_weight, "unit": "lb", "isEstimate": True},
                },
                {"name": "Push-up", "sets": 3, "reps": 10},
            ],
        }
    ]
    days[1]["sessions"] = [
        {"type": "dance", "title": "Dance class", "minutes": 90, "intensity": "high"}
    ]
    return {"weekStart": str(start), "summary": summary, "days": days}


def as_draft(week):
    """The same week as the agent writes it, with weekdays instead of dates."""
    names = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
    days = [{"day": n, "sessions": d["sessions"]} for n, d in zip(names, week["days"])]
    return week | {"days": days}
