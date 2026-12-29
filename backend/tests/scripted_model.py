"""A stand-in for the model that plays back prepared answers."""

import json


def ask_tool(name, args=None):
    call = {"name": name, "arguments": args if isinstance(args, str) else json.dumps(args or {})}
    return {
        "role": "assistant",
        "content": None,
        "tool_calls": [{"id": "call_1", "type": "function", "function": call}],
    }


def say(text):
    return {"role": "assistant", "content": text}


class Script:
    """Plays back answers and records what the model was sent."""

    def __init__(self, *answers):
        self.answers, self.seen = list(answers), []

    async def __call__(self, messages, tools, allow_tools):
        self.seen.append((list(messages), allow_tools))
        return self.answers.pop(0)

    def result(self, call=-1):
        """The last tool result, as the model saw it."""
        return json.loads(self.seen[call][0][-1]["content"])
