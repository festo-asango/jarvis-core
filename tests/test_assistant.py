from datetime import datetime

import pytest

from jarvis import Assistant, Reply, SkillRegistry
from jarvis.calculator import CalcError, calculate
from jarvis.memory import NoteStore
from jarvis.router import IntentRouter, normalize
from jarvis.skills import builtin
from jarvis.system import RecordingSystem, resolve_site

FIXED = datetime(2026, 12, 14, 9, 5)


@pytest.fixture
def system():
    return RecordingSystem()


@pytest.fixture
def jarvis(tmp_path, system):
    return Assistant(system=system, notes=NoteStore(tmp_path / "notes.json"), clock=lambda: FIXED)


def say(j, text):
    turn = j.handle(text)
    return turn.reply.text if turn else None


# ---------------------------------------------------------------- routing
@pytest.mark.parametrize(
    "utterance, skill, slots",
    [
        ("what time is it", "time_now", {}),
        ("Jarvis, what's the time?", "time_now", {}),
        ("open youtube", "open_thing", {"target": "youtube"}),
        ("hey jarvis can you please open notepad", "open_thing", {"target": "notepad"}),
        (
            "search for python decorators on youtube",
            "web_search",
            {"query": "python decorators", "engine": "youtube"},
        ),
        ("what is 12 times 7", "calc", {"expr": "12 times 7"}),
        ("take a note: buy milk", "note_add", {"text": "buy milk"}),
        ("shut down the computer", "power", {"action": "shut down"}),
        ("play lofi beats", "play", {"query": "lofi beats"}),
    ],
)
def test_pattern_routing(utterance, skill, slots):
    intent = IntentRouter(builtin).route(utterance)
    assert intent.skill is not None and intent.skill.name == skill
    assert intent.confidence == 1.0
    for k, v in slots.items():
        assert intent.slots[k] == v


@pytest.mark.parametrize(
    "utterance, skill",
    [
        ("tell me the current time", "time_now"),
        ("make me laugh a little", "joke"),
        ("show me what you are able to do", "help_skill"),
    ],
)
def test_fuzzy_routing(utterance, skill):
    intent = IntentRouter(builtin).route(utterance)
    assert intent.skill is not None and intent.skill.name == skill
    assert 0.5 < intent.confidence < 1.0


def test_unknown_utterance_is_unmatched():
    assert not IntentRouter(builtin).route("xylophone quantum banana").matched


def test_normalize_strips_politeness():
    assert normalize("Hey Jarvis, could you please open chrome please?") == "open chrome"


# ------------------------------------------------------------------ skills
def test_time_and_date(jarvis):
    assert say(jarvis, "what time is it") == "It's 9:05 AM."
    assert say(jarvis, "what's today's date") == "Today is Monday, December 14, 2026."


def test_open_website_and_app(jarvis, system):
    assert say(jarvis, "open my email") == "Opening gmail."
    assert say(jarvis, "launch notepad") == "Launching notepad."
    assert system.calls == [("open_url", "https://mail.google.com"), ("open_app", "notepad")]


def test_unknown_app_falls_back_to_search(jarvis, system):
    reply = say(jarvis, "open blender studio")
    assert "searched" in reply
    assert system.calls[-1] == ("open_url", "https://www.google.com/search?q=blender+studio")


def test_search(jarvis, system):
    say(jarvis, "google how to center a div")
    assert system.calls == [("open_url", "https://www.google.com/search?q=how+to+center+a+div")]


def test_calculator_skill(jarvis):
    assert say(jarvis, "what is 15 percent of 240") == "That's 36."
    assert say(jarvis, "calculate 2 to the power of 10") == "That's 1024."
    assert say(jarvis, "what's 1 divided by 0").startswith("Sorry")


def test_notes_persist(tmp_path, system):
    path = tmp_path / "notes.json"
    j = Assistant(system=system, notes=NoteStore(path))
    say(j, "remember that the demo is on friday")
    j2 = Assistant(system=system, notes=NoteStore(path))
    assert "the demo is on friday" in say(j2, "read my notes")


def test_destructive_actions_need_confirmation(jarvis, system):
    assert "really" in say(jarvis, "shut down the computer")
    assert system.calls == []
    assert say(jarvis, "no") == "Okay, cancelled."
    assert system.calls == []
    say(jarvis, "restart my laptop")
    assert "restart" in say(jarvis, "yes")
    assert system.calls == [("power", "restart")]


def test_new_command_drops_pending_confirmation(jarvis, system):
    say(jarvis, "lock the screen")
    assert say(jarvis, "what time is it") == "It's 9:05 AM."
    say(jarvis, "yes")  # no longer refers to the lock
    assert ("power", "lock") not in system.calls


def test_wake_word(tmp_path, system):
    j = Assistant(
        system=system, notes=NoteStore(tmp_path / "n.json"), wake_word="jarvis", clock=lambda: FIXED
    )
    assert j.handle("what time is it") is None  # not addressed to Jarvis
    assert say(j, "Jarvis what time is it") == "It's 9:05 AM."
    assert say(j, "jarvis") == "Yes?"


def test_goodbye_ends_session(jarvis):
    say(jarvis, "goodbye")
    assert not jarvis.active


def test_brain_fallback(tmp_path, system):
    class EchoBrain:
        def answer(self, text, history):
            return f"(brain) {text}"

    j = Assistant(system=system, notes=NoteStore(tmp_path / "n.json"), brain=EchoBrain())
    assert say(j, "explain quantum entanglement") == "(brain) explain quantum entanglement"


def test_custom_skill_registry_and_crash_isolation(tmp_path, system):
    reg = SkillRegistry()

    @reg.skill(r"weather in (?P<city>.+)")
    def weather(ctx, slots):
        return Reply(f"Sunny in {slots['city'].title()}.")

    @reg.skill(r"crash")
    def crash(ctx, slots):
        raise RuntimeError("kaboom")

    j = Assistant(registry=reg, system=system, notes=NoteStore(tmp_path / "n.json"))
    assert say(j, "weather in nairobi") == "Sunny in Nairobi."
    assert "kaboom" in say(j, "crash")
    with pytest.raises(ValueError):
        reg.skill(r"x", name="weather")(lambda c, s: "")


# -------------------------------------------------------------- calculator
@pytest.mark.parametrize(
    "expr, expected",
    [
        ("2 plus 2", 4),
        ("(3 + 4) * 2", 14),
        ("sqrt 16", 4),
        ("2 ^ 8", 256),
        ("10 mod 3", 1),
        ("-5 squared", -25),
        ("pi", 3.141592653589793),
    ],
)
def test_calculator(expr, expected):
    assert calculate(expr) == pytest.approx(expected)


@pytest.mark.parametrize(
    "evil",
    [
        "__import__('os').system('echo pwned')",
        "().__class__",
        "open('x')",
        "9 ** 9 ** 9",
        "[1, 2]",
        "lambda: 1",
    ],
)
def test_calculator_rejects_unsafe_input(evil):
    with pytest.raises(CalcError):
        calculate(evil)


def test_resolve_site():
    assert resolve_site("GitHub") == "https://github.com"
    assert resolve_site("example.org") == "https://example.org"
    assert resolve_site("cat videos").startswith("https://www.google.com/search?q=cat+videos")
