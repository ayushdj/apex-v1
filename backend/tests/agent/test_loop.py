"""The agent loop, with a scripted stand-in for the model."""

import json
from datetime import date, timedelta

from app import database
from app.agent.loop import MAX_MODEL_CALLS, respond
from app.agent.tools import TOOLS
from tests.sample import as_draft, week
from tests.scripted_model import Script, ask_tool, say

ME = "user_1"
MONDAY = date.today() + timedelta(days=7 - date.today().weekday())  # next week


async def talk(db, text, *answers, user=ME):
    script = Script(*answers)
    return await respond(db, user, text, "America/New_York", script), script


async def draft(db, **changes):
    return await talk(
        db,
        "Plan my week",
        ask_tool("propose_plan", as_draft(week(start=MONDAY, **changes))),
        say("Shall I save it?"),
    )


async def test_draft_then_yes_saves_the_plan(db):
    reply, _ = await draft(db)
    assert reply.draft and not reply.saved
    assert await database.get_active_plan(db, ME, MONDAY) is None

    reply, script = await talk(db, "yes", ask_tool("save_plan"), say("Saved!"))
    assert reply.saved.status == "active"
    assert await database.get_active_plan(db, ME, MONDAY) == reply.saved
    system = script.seen[0][0][0]["content"]
    assert "Goblet squat" in system.split("Draft waiting for approval")[1]


async def test_cannot_draft_and_save_in_one_turn(db):
    reply, script = await talk(
        db,
        "Plan my week and just save it",
        ask_tool("propose_plan", as_draft(week(start=MONDAY))),
        ask_tool("save_plan"),
        say("Here it is. Shall I save it?"),
    )
    assert "error" in script.result()
    assert reply.draft and not reply.saved
    assert await database.get_active_plan(db, ME, MONDAY) is None


async def test_old_draft_cannot_be_saved_alongside_a_new_one(db):
    await draft(db)
    reply, script = await talk(
        db,
        "Make it lighter",
        ask_tool("propose_plan", as_draft(week(start=MONDAY, squat_weight=20))),
        ask_tool("save_plan"),
        say("Lighter now. Save it?"),
    )
    assert "error" in script.result() and not reply.saved


async def test_changing_one_day_keeps_the_others(db):
    first, _ = await draft(db)
    change = as_draft(week(start=MONDAY, squat_weight=20))
    change["days"] = change["days"][:1]
    second, _ = await talk(
        db, "Lighter Monday", ask_tool("propose_plan", change), say("Save it?")
    )
    assert second.draft.days[0].sessions[0].exercises[0].weight.value == 20
    assert second.draft.days[1:] == first.draft.days[1:]


async def test_redrafting_the_same_week_keeps_the_waiting_draft(db):
    first, _ = await draft(db)
    again, script = await draft(db, summary="Reworded")
    assert "Nothing changed" in script.result()["error"] and not again.draft
    assert (await database.get_shown_draft(db, ME)).id == first.draft.id


async def test_weekdays_become_the_right_dates(db):
    reply, _ = await draft(db)
    dance = [d.date for d in reply.draft.days if d.sessions and d.sessions[0].type == "dance"]
    assert dance == [MONDAY + timedelta(days=1)]


async def test_a_draft_that_misses_a_usual_dance_day_is_flagged(db):
    salsa = {"name": "Salsa", "type": "dance", "days": ["Thu"], "minutes": 60, "intensity": "high"}
    _, script = await talk(
        db,
        "I dance on Thursdays",
        ask_tool("update_profile", {"activities": [salsa]}),
        ask_tool("propose_plan", as_draft(week(start=MONDAY))),
        say("Hm."),
    )
    flagged = " ".join(script.result()["check"])
    assert "usually have Salsa on Thu" in flagged and "dance on Tue" in flagged


async def test_a_new_week_needs_all_its_days(db):
    part = as_draft(week(start=MONDAY))
    part["days"] = part["days"][:1]
    reply, script = await talk(
        db, "Plan my week", ask_tool("propose_plan", part), say("Sorry.")
    )
    assert "error" in script.result() and not reply.draft


async def test_cannot_save_without_a_draft(db):
    reply, script = await talk(db, "save", ask_tool("save_plan"), say("Nothing yet."))
    assert "error" in script.result() and not reply.saved


async def test_a_draft_that_breaks_a_rule_goes_back_to_the_model(db):
    bad = as_draft(week(start=MONDAY))
    bad["days"][0]["sessions"][0]["intensity"] = "high"
    reply, script = await talk(
        db,
        "Plan my week",
        ask_tool("propose_plan", bad),
        ask_tool("propose_plan", as_draft(week(start=MONDAY))),
        say("Shall I save it?"),
    )
    assert "before Dance class" in script.result(1)["problems"][0]
    assert reply.draft.version == 1


async def test_bad_tool_calls_are_reported_to_the_model(db):
    twice = as_draft(week(start=MONDAY))
    twice["days"].append(twice["days"][0])
    reply, script = await talk(
        db,
        "hi",
        ask_tool("propose_plan", '{"weekStart": '),
        ask_tool("propose_plan", {"weekStart": "soon"}),
        ask_tool("delete_everything"),
        ask_tool("propose_plan", "[]"),
        ask_tool("propose_plan", twice),
        say("Sorry."),
    )
    assert all("error" in script.result(i) for i in range(1, 6))
    assert "only once" in script.result(5)["error"] and not reply.draft


async def test_profile_is_remembered_and_null_erases_nothing(db):
    await talk(
        db,
        "I'm vegetarian",
        ask_tool("update_profile", {"diet": "vegetarian", "goals": ["strength"]}),
        say("Got it."),
    )
    _, script = await talk(
        db,
        "I want stamina too",
        ask_tool("update_profile", {"diet": None, "goals": ["strength", "stamina"]}),
        say("Noted."),
    )
    profile = await database.get_profile(db, ME)
    assert (profile.diet, profile.goals) == ("vegetarian", ["strength", "stamina"])
    assert profile.timezone == "America/New_York"
    assert "vegetarian" in script.seen[0][0][0]["content"]


async def test_history_is_sent_but_only_the_users_own(db):
    await talk(db, "I dance", say("Which days?"))
    await talk(db, "secret", say("ok"), user="user_2")
    _, script = await talk(db, "Tuesdays", say("Great."))
    sent = [m["content"] for m in script.seen[0][0][1:]]
    assert sent == ["I dance", "Which days?", "Tuesdays"]


async def test_stops_when_the_model_keeps_calling_tools(db):
    reply, script = await talk(
        db, "hi", *[ask_tool("save_plan") for _ in range(MAX_MODEL_CALLS)]
    )
    assert len(script.seen) == MAX_MODEL_CALLS
    assert script.seen[-1][1] is False
    assert reply.text


def test_tool_descriptions_leave_out_ids_and_references():
    text = json.dumps(TOOLS)
    assert "$ref" not in text and '"id"' not in text
