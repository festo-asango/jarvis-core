"""Built-in skills."""

from __future__ import annotations

import random
from typing import TYPE_CHECKING
from urllib.parse import quote_plus

from .calculator import CalcError, calculate, format_number
from .skill import Reply, SkillRegistry
from .system import SITES, resolve_site

if TYPE_CHECKING:
    from .assistant import Context

builtin = SkillRegistry()


@builtin.skill(
    r"(?:what(?:'s| is) the )?time(?: is it)?(?: now)?",
    r"what time is it(?: now)?",
    examples=["what's the time", "tell me the time", "current time", "what's the clock say"],
    priority=10,
)
def time_now(ctx: Context, slots: dict[str, str]) -> str:
    """Tell the current time."""
    return f"It's {ctx.now().strftime('%I:%M %p').lstrip('0')}."


@builtin.skill(
    r"(?:what(?:'s| is) )?(?:the |today's )?date(?: today)?",
    r"what day is (?:it|today)",
    examples=["what's today's date", "what day is it", "today's date"],
    priority=10,
)
def date_today(ctx: Context, slots: dict[str, str]) -> str:
    """Tell today's date."""
    return f"Today is {ctx.now().strftime('%A, %B %d, %Y').replace(' 0', ' ')}."


@builtin.skill(
    r"(?:search|google|look up)(?: for)? (?P<query>.+?)(?: on (?P<engine>google|youtube|github|wikipedia))?",
    examples=["search for python tutorials", "google the weather"],
    priority=5,
)
def web_search(ctx: Context, slots: dict[str, str]) -> str:
    """Search the web (Google, YouTube, GitHub or Wikipedia)."""
    q, engine = slots["query"], slots.get("engine", "google")
    urls = {
        "google": "https://www.google.com/search?q={}",
        "youtube": "https://www.youtube.com/results?search_query={}",
        "github": "https://github.com/search?q={}",
        "wikipedia": "https://en.wikipedia.org/w/index.php?search={}",
    }
    ctx.system.open_url(urls[engine].format(quote_plus(q)))
    names = {"google": "Google", "youtube": "YouTube", "github": "GitHub", "wikipedia": "Wikipedia"}
    return f"Searching {names[engine]} for {q}."


@builtin.skill(
    r"play (?P<query>.+?)(?: on youtube)?",
    examples=["play some music", "play lofi beats"],
    priority=4,
)
def play(ctx: Context, slots: dict[str, str]) -> str:
    """Play something on YouTube."""
    ctx.system.open_url(
        f"https://www.youtube.com/results?search_query={quote_plus(slots['query'])}"
    )
    return f"Playing {slots['query']} on YouTube."


@builtin.skill(
    r"(?:open|launch|start|run) (?P<target>.+)",
    examples=["open youtube", "launch notepad", "open my email"],
    priority=3,
)
def open_thing(ctx: Context, slots: dict[str, str]) -> str:
    """Open a website or an application."""
    target = slots["target"].lower().removeprefix("my ").removeprefix("the ").strip()
    aliases = {"email": "gmail", "mail": "gmail", "browser": "google"}
    target = aliases.get(target, target)
    if target in SITES or ("." in target and " " not in target):
        ctx.system.open_url(resolve_site(target))
        return f"Opening {target}."
    if ctx.system.open_app(target):
        return f"Launching {target}."
    ctx.system.open_url(resolve_site(target))
    return f"I couldn't find an app called {target}, so I searched for it."


@builtin.skill(
    r"(?:what(?:'s| is)|calculate|compute|how much is|solve) (?P<expr>[-\d(.].*|sqrt.*|square root.*|pi.*)",
    examples=["calculate 12 times 7", "what is 2 plus 2"],
    priority=8,
)
def calc(ctx: Context, slots: dict[str, str]) -> str:
    """Do arithmetic: "what is 15 percent of 240", "calculate sqrt 2"."""
    try:
        return f"That's {format_number(calculate(slots['expr']))}."
    except (CalcError, ValueError, OverflowError) as exc:
        return f"Sorry, I couldn't calculate that ({exc})."


@builtin.skill(
    r"(?:take a note|note that|remember that|make a note)[:,]? (?P<text>.+)",
    examples=["take a note buy milk", "remember that the meeting is at 3"],
    priority=6,
)
def note_add(ctx: Context, slots: dict[str, str]) -> str:
    """Save a note."""
    ctx.notes.add(slots["text"])
    return "Got it, I've noted that down."


@builtin.skill(
    r"(?:read|show|list|what are) (?:my |the )?notes",
    examples=["read my notes", "what did I note", "show notes"],
    priority=6,
)
def note_list(ctx: Context, slots: dict[str, str]) -> str:
    """Read back saved notes."""
    notes = ctx.notes.all()
    if not notes:
        return "You don't have any notes yet."
    items = "; ".join(f"{i}. {n.text}" for i, n in enumerate(notes[-5:], 1))
    return f"You have {len(notes)} note{'s' if len(notes) != 1 else ''}. Latest: {items}"


@builtin.skill(
    r"(?:clear|delete) (?:all )?(?:my )?notes",
    priority=6,
)
def note_clear(ctx: Context, slots: dict[str, str]) -> Reply:
    """Delete all notes (asks first)."""

    def do() -> Reply:
        return Reply(f"Deleted {ctx.notes.clear()} notes.")

    return Reply("Are you sure you want to delete all your notes?", confirm=do)


@builtin.skill(
    r"(?P<action>shut ?down|restart|reboot|lock)(?: the| my)? (?:computer|pc|laptop|system|screen)",
    examples=["shut down the computer", "restart my laptop", "lock the screen"],
    priority=7,
)
def power(ctx: Context, slots: dict[str, str]) -> Reply:
    """Shut down, restart or lock the computer (asks first)."""
    action = slots["action"].replace(" ", "").replace("reboot", "restart")

    def do() -> Reply:
        ctx.system.power(action)
        if action == "lock":
            return Reply("Locking.")
        return Reply(
            f"Okay, {'shutting down' if action == 'shutdown' else 'restarting'} in 5 seconds."
        )

    spoken = "shut down" if action == "shutdown" else action
    return Reply(f"Do you really want me to {spoken} the computer?", confirm=do)


@builtin.skill(
    r"(?:system|computer|pc) (?:info|status|stats)",
    r"how(?:'s| is) (?:my|the) (?:computer|pc|system)(?: doing)?",
    examples=["system status", "how is my computer doing", "battery level"],
)
def system_info(ctx: Context, slots: dict[str, str]) -> str:
    """Report OS, CPU, memory and battery."""
    info = ctx.system.info()
    return ". ".join(f"{k}: {v}" for k, v in info.items()) + "."


@builtin.skill(
    r"(?:hi|hello|hey|good (?:morning|afternoon|evening))(?: jarvis)?",
    examples=["hello there", "good morning"],
    priority=1,
)
def greet(ctx: Context, slots: dict[str, str]) -> str:
    """Say hello."""
    h = ctx.now().hour
    part = "morning" if h < 12 else "afternoon" if h < 17 else "evening"
    return f"Good {part}{', ' + ctx.user_name if ctx.user_name else ''}. How can I help?"


@builtin.skill(
    r"tell me a joke|(?:say|tell) something funny|joke",
    examples=["make me laugh", "know any jokes"],
)
def joke(ctx: Context, slots: dict[str, str]) -> str:
    """Tell a programming joke."""
    return random.choice(
        [
            "There are 10 kinds of people: those who understand binary and those who don't.",
            "I would tell you a UDP joke, but you might not get it.",
            "A SQL query walks into a bar, walks up to two tables and asks: can I join you?",
            "Why do Python programmers wear glasses? Because they can't C.",
        ]
    )


@builtin.skill(
    r"(?:help|what can you do|commands|list (?:your )?skills)",
    examples=["what are your abilities", "show me what you can do"],
)
def help_skill(ctx: Context, slots: dict[str, str]) -> str:
    """List what I can do."""
    lines = [
        f"- {s.name.replace('_', ' ')}: {s.description}" for s in ctx.registry if s.description
    ]
    return "Here's what I can do:\n" + "\n".join(lines)


@builtin.skill(
    r"(?:goodbye|bye|exit|quit|stop|go to sleep|shut up)",
    examples=["see you later", "that's all"],
)
def goodbye(ctx: Context, slots: dict[str, str]) -> Reply:
    """End the session."""
    return Reply("Goodbye. I'll be here if you need me.", end_session=True)
