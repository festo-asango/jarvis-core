"""The assistant: routing, confirmation dialogue, wake word, fallback brain."""

from __future__ import annotations

import re
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

from .memory import NoteStore
from .router import Intent, IntentRouter
from .skill import Reply, SkillRegistry
from .skills import builtin
from .system import LocalSystem, System

_YES = re.compile(r"^(yes|yeah|yep|sure|do it|confirm|go ahead|ok(ay)?)\b", re.IGNORECASE)
_NO = re.compile(r"^(no|nope|cancel|stop|don't|never ?mind)\b", re.IGNORECASE)


class Brain(Protocol):
    """Fallback for utterances no skill handles (e.g. an LLM or a search API)."""

    def answer(self, text: str, history: list[tuple[str, str]]) -> str | None: ...


class NullBrain:
    def answer(self, text: str, history: list[tuple[str, str]]) -> str | None:
        return None


@dataclass
class Context:
    """Everything a skill may touch. Swapped for fakes in tests."""

    system: System
    notes: NoteStore
    registry: SkillRegistry
    user_name: str = ""
    clock: Callable[[], datetime] = datetime.now
    history: deque[tuple[str, str]] = field(default_factory=lambda: deque(maxlen=20))

    def now(self) -> datetime:
        return self.clock()


@dataclass
class Turn:
    heard: str
    reply: Reply
    intent: Intent | None = None


class Assistant:
    def __init__(
        self,
        *,
        registry: SkillRegistry | None = None,
        system: System | None = None,
        notes: NoteStore | None = None,
        brain: Brain | None = None,
        wake_word: str | None = None,
        user_name: str = "",
        clock: Callable[[], datetime] = datetime.now,
    ) -> None:
        self.registry = registry if registry is not None else builtin
        self.router = IntentRouter(self.registry)
        self.ctx = Context(
            system=system or LocalSystem(),
            notes=notes or NoteStore(),
            registry=self.registry,
            user_name=user_name,
            clock=clock,
        )
        self.brain = brain or NullBrain()
        self.wake_word = wake_word.lower() if wake_word else None
        self._pending: Callable[[], Reply] | None = None
        self.active = True

    def _strip_wake_word(self, text: str) -> str | None:
        """Return the command after the wake word, or None if it wasn't said."""
        if not self.wake_word:
            return text
        m = re.search(rf"\b{re.escape(self.wake_word)}\b[,!.]?\s*(.*)", text, re.IGNORECASE)
        return m.group(1) if m else None

    def handle(self, text: str) -> Turn | None:
        """Process one utterance. Returns None when it was ignored (no wake word)."""
        text = text.strip()
        if not text:
            return None

        if self._pending is not None:
            action, self._pending = self._pending, None
            if _YES.match(text):
                return self._record(Turn(text, action()))
            if _NO.match(text):
                return self._record(Turn(text, Reply("Okay, cancelled.")))
            # anything else: drop the pending action and treat as a new command

        command = self._strip_wake_word(text)
        if command is None:
            return None
        if not command:
            return self._record(Turn(text, Reply("Yes?")))

        intent = self.router.route(command)
        if intent.skill is not None:
            try:
                reply = intent.skill.handle(self.ctx, intent.slots)
            except Exception as exc:  # a broken skill must not kill the assistant
                reply = Reply(f"Something went wrong running {intent.skill.name}: {exc}")
        else:
            answer = self.brain.answer(command, list(self.ctx.history))
            reply = Reply(answer or "Sorry, I don't know how to do that yet. Say 'help'.")

        if reply.confirm is not None:
            self._pending = reply.confirm
        if reply.end_session:
            self.active = False
        return self._record(Turn(text, reply, intent))

    def _record(self, turn: Turn) -> Turn:
        self.ctx.history.append((turn.heard, turn.reply.text))
        return turn
