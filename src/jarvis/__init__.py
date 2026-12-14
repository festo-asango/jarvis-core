"""jarvis-core: a modular, testable desktop voice assistant."""

from .assistant import Assistant, Brain, Context
from .router import Intent, IntentRouter
from .skill import Reply, Skill, SkillRegistry
from .skills import builtin

__all__ = [
    "Assistant",
    "Brain",
    "Context",
    "Intent",
    "IntentRouter",
    "Reply",
    "Skill",
    "SkillRegistry",
    "builtin",
]
__version__ = "0.1.0"
