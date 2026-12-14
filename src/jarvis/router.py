"""Intent routing: turn an utterance into (skill, slots, confidence).

Two stages:

1. **Patterns.** Regexes with named groups give exact matches and slot values
   (``open (?P<target>.+)`` gives ``{"target": "youtube"}``). Confidence 1.0.
2. **Fuzzy fallback.** If nothing matches, the utterance is compared with each
   skill's example phrases using a blend of token overlap (Jaccard) and
   character similarity (``difflib``). This catches paraphrases such as
   "what's the clock say" for ``time`` without any ML dependency.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from .skill import Skill, SkillRegistry

_FILLER = re.compile(
    r"^(?:(?:hey|ok|okay|yo)\s+)?(?:jarvis[,!.]?\s*)?(?:(?:please|can you|could you|would you)\s+)*",
    re.IGNORECASE,
)
_PUNCT = re.compile(r"[^\w\s:+\-*/().%^']")


def normalize(text: str) -> str:
    text = text.strip()
    text = _FILLER.sub("", text)
    text = re.sub(r"\s+please[.!?]*$", "", text, flags=re.IGNORECASE)
    text = text.rstrip(" ?!.")
    return re.sub(r"\s+", " ", text).strip()


def _tokens(text: str) -> set[str]:
    return set(_PUNCT.sub(" ", text.lower()).split())


def similarity(a: str, b: str) -> float:
    ta, tb = _tokens(a), _tokens(b)
    jaccard = len(ta & tb) / len(ta | tb) if ta | tb else 0.0
    chars = SequenceMatcher(None, a.lower(), b.lower()).ratio()
    return 0.6 * jaccard + 0.4 * chars


@dataclass
class Intent:
    skill: Skill | None
    slots: dict[str, str] = field(default_factory=dict)
    confidence: float = 0.0
    text: str = ""

    @property
    def matched(self) -> bool:
        return self.skill is not None


class IntentRouter:
    def __init__(self, registry: SkillRegistry, fuzzy_threshold: float = 0.55) -> None:
        self.registry = registry
        self.fuzzy_threshold = fuzzy_threshold

    def route(self, utterance: str) -> Intent:
        text = normalize(utterance)
        if not text:
            return Intent(None, text=text)
        for s in self.registry:
            for pattern in s.patterns:
                m = pattern.fullmatch(text)
                if m:
                    slots = {k: v.strip() for k, v in m.groupdict().items() if v is not None}
                    return Intent(s, slots, 1.0, text)
        best: tuple[float, Skill | None] = (0.0, None)
        for s in self.registry:
            for ex in s.examples:
                score = similarity(text, ex)
                if score > best[0]:
                    best = (score, s)
        if best[1] is not None and best[0] >= self.fuzzy_threshold:
            return Intent(best[1], {}, round(best[0], 3), text)
        return Intent(None, confidence=round(best[0], 3), text=text)
