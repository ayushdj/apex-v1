"""The three tools, as described to the model."""

import json

from ...models import ProfileFields, WeekDraft


def _schema(model) -> dict:
    """The model's JSON schema with references filled in, since not every
    provider follows them."""
    root = model.model_json_schema()
    defs = root.pop("$defs", {})

    def fill(node):
        if isinstance(node, list):
            return [fill(n) for n in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            return fill(defs[node["$ref"].split("/")[-1]])
        return {k: fill(v) for k, v in node.items()}

    return fill(root)


def _tool(name: str, description: str, parameters: dict) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": parameters,
        },
    }


# Examples help models get the nested format right the first time.
PROFILE_EXAMPLE = {
    "goals": ["run a 10K"],
    "activities": [
        {
            "name": "Ballet class",
            "type": "dance",
            "days": ["Sat"],
            "minutes": 60,
            "intensity": "medium",
        }
    ],
    "availableDays": ["Mon", "Fri"],
    # One without a weight, because models copy what they see here.
    "currentLifts": [
        {"exercise": "Hip thrust"},
        {"exercise": "Incline press", "weight": {"value": 47.5, "unit": "lb"}},
    ],
}
DAY_EXAMPLE = {
    "day": "Mon",
    "sessions": [
        {
            "type": "strength",
            "title": "Upper body",
            "minutes": 45,
            "intensity": "medium",
            "focus": ["back", "core"],
            "exercises": [
                {
                    "name": "Cable row",
                    "sets": 3,
                    "reps": 10,
                    "weight": {"value": 20, "unit": "kg", "isEstimate": True},
                },
                {"name": "Plank", "sets": 3, "seconds": 30},
            ],
        },
        {
            "type": "cardio",
            "title": "Easy bike ride",
            "minutes": 20,
            "intensity": "low",
        },
    ],
}

TOOLS = [
    _tool(
        "update_profile",
        "Remember lasting facts the user told you, never guesses. Leave out a lift's "
        "weight if they didn't give it. Send only the fields that changed. "
        "A list replaces the saved one, so include the items to keep. "
        f"Example of the format: {json.dumps(PROFILE_EXAMPLE)}",
        _schema(ProfileFields),
    ),
    _tool(
        "propose_plan",
        "Draft a week, or change one, for the user to review. For a new week, "
        "include all 7 days. To change the waiting draft or saved plan, "
        "send only the days that change, each with all its sessions. The other days "
        "are kept. A rest day has an empty sessions list. "
        f"Example of one day: {json.dumps(DAY_EXAMPLE)}",
        _schema(WeekDraft),
    ),
    _tool(
        "save_plan",
        "Save the draft the user was last shown. Use only after they clearly "
        "approve it.",
        {"type": "object", "properties": {}},
    ),
]
