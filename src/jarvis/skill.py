"""Skills: the unit of capability in Jarvis.

A skill declares *when* it applies (regex patterns with named groups, plus
example phrases for fuzzy matching) and *what* it does (``handle``). Skills
are registered with a :class:`SkillRegistry`, usually via the ``@skill``
decorator.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from .assistant import Context


@dataclass
class Reply:
    text: str
    #: when set, the assistant asks for a yes/no and runs this on "yes"
    confirm: Callable[[], Reply] | None = None
    data: dict[str, Any] = field(default_factory=dict)
    end_session: bool = False


Handler = Callable[["Context", dict[str, str]], Reply | str]


@dataclass
class Skill:
    name: str
    handler: Handler
    patterns: list[re.Pattern[str]]
    examples: list[str] = field(default_factory=list)
    description: str = ""
    priority: int = 0

    def handle(self, ctx: Context, slots: dict[str, str]) -> Reply:
        out = self.handler(ctx, slots)
        return out if isinstance(out, Reply) else Reply(str(out))


class SkillRegistry:
    def __init__(self) -> None:
        self._skills: dict[str, Skill] = {}

    def register(self, s: Skill) -> Skill:
        if s.name in self._skills:
            raise ValueError(f"skill {s.name!r} already registered")
        self._skills[s.name] = s
        return s

    def skill(
        self,
        *patterns: str,
        name: str | None = None,
        examples: Iterable[str] = (),
        priority: int = 0,
    ) -> Callable[[Handler], Handler]:
        """Decorator: ``@registry.skill(r"open (?P<site>\\w+)", examples=["open youtube"])``."""

        def deco(fn: Handler) -> Handler:
            self.register(
                Skill(
                    name=name or fn.__name__,
                    handler=fn,
                    patterns=[re.compile(p, re.IGNORECASE) for p in patterns],
                    examples=list(examples),
                    description=(fn.__doc__ or "").strip().splitlines()[0] if fn.__doc__ else "",
                    priority=priority,
                )
            )
            return fn

        return deco

    def __iter__(self):
        return iter(sorted(self._skills.values(), key=lambda s: (-s.priority, s.name)))

    def __len__(self) -> int:
        return len(self._skills)

    def __getitem__(self, name: str) -> Skill:
        return self._skills[name]

    def merge(self, other: SkillRegistry) -> SkillRegistry:
        for s in other._skills.values():
            self.register(s)
        return self
