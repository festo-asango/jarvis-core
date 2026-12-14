# 🤖 jarvis-core

**A modular, testable desktop voice assistant for Windows, macOS and Linux, inspired by
Tony Stark's J.A.R.V.I.S.**

![CI](https://github.com/festo-asango/jarvis-core/actions/workflows/ci.yml/badge.svg)
![Python](https://img.shields.io/badge/python-3.10%2B-blue)
![Platforms](https://img.shields.io/badge/platform-windows%20%7C%20macos%20%7C%20linux-lightgrey)
![License](https://img.shields.io/badge/license-MIT-green)

Talk to it (or type), and it opens apps and websites, searches, does maths, keeps notes,
reports system health, and asks before doing anything destructive. Every capability is a
**plugin skill**, and every OS action goes through an interface that tests can fake, so the
whole assistant is unit-tested without a microphone or a real desktop.

```
you > open my email
jarvis > Opening gmail.
you > what is 15 percent of 240
jarvis > That's 36.
you > search for python decorators on youtube
jarvis > Searching YouTube for python decorators.
you > take a note: ship emberdb v0.2
jarvis > Got it, I've noted that down.
you > shut down the computer
jarvis > Do you really want me to shut down the computer?
you > no
jarvis > Okay, cancelled.
```

## Quick start

```bash
pip install -e .                 # text mode, no extra dependencies
jarvis --name Tony

pip install -e ".[voice,stats]"  # microphone + speech + CPU/battery stats
jarvis --voice --wake-word jarvis

jarvis --once "what time is it"  # one-shot, handy for hotkeys and scripts
```

## Architecture

```mermaid
flowchart LR
    MIC[🎙 SpeechListener<br/>or keyboard] --> A[Assistant]
    A --> WW{wake word?}
    WW -- yes --> R[IntentRouter]
    R -- "1. regex + named slots" --> S[Skill]
    R -- "2. fuzzy match on examples" --> S
    R -- no match --> B[Brain fallback<br/>pluggable LLM]
    S --> SYS[System interface<br/>browser · apps · power]
    S --> N[(NoteStore JSON)]
    S -- "Reply(confirm=...)" --> C[yes/no confirmation]
    A --> SPK[🔊 SpeechSpeaker<br/>or console]
```

| Module | What it does |
|---|---|
| `router.py` | Strips fillers ("hey jarvis, could you please…"), matches regex patterns with **named-group slots**, then falls back to a **fuzzy matcher** (token Jaccard + `difflib`) over example phrases. |
| `skill.py` | `Skill`, `Reply` and the `SkillRegistry` with its `@registry.skill(...)` decorator. |
| `skills.py` | 15 built-in skills: time, date, open site/app, search, play, calculator, notes, power, system info, jokes, help… |
| `assistant.py` | Dialogue state: wake word, **two-step confirmation** for destructive actions, history, crash isolation, a `Brain` fallback hook. |
| `calculator.py` | **Safe** arithmetic over a whitelisted AST ("15 percent of 240", "sqrt 16", "2 to the power of 10"). Never `eval`. |
| `system.py` | Cross-platform actions (`webbrowser`, `start`, `open -a`, `systemctl`…) behind a `System` protocol, plus a `RecordingSystem` test double. |
| `voice.py` | Optional speech in and out (`SpeechRecognition`, `pyttsx3`), degrading to text when not installed. |

## Writing a skill

```python
from jarvis import Assistant, Reply, builtin

@builtin.skill(
    r"weather in (?P<city>.+)",                  # exact pattern, `city` becomes a slot
    examples=["how's the weather", "is it raining"],  # for fuzzy matching
)
def weather(ctx, slots):
    """Report the weather."""
    return Reply(f"Checking the weather in {slots.get('city', 'your area')}.")

Assistant().handle("Jarvis, weather in Nairobi").reply.text
```

Return `Reply(text, confirm=callable)` to make Jarvis ask "are you sure?" first.

## Plugging in an LLM brain

Anything with `answer(text, history) -> str | None` can handle requests no skill matches:

```python
class MyBrain:
    def answer(self, text, history):
        return call_your_favourite_model(text, history)

Assistant(brain=MyBrain())
```

## Security notes

- Spoken input is untrusted: the calculator interprets a whitelisted AST and caps exponents,
  and the tests try code-injection payloads against it.
- Shutdown, restart, lock and clearing notes require an explicit **yes**. Any other command
  cancels the pending action.

## Testing

```bash
pip install -e ".[dev]"
pytest
```

40 tests cover routing (patterns and fuzzy), slot extraction, every built-in skill against a
fake OS, confirmation flows, wake word, persistence, custom skills, crash isolation and
calculator safety.

## Roadmap

- [ ] Offline wake-word detection (Porcupine / openWakeWord)
- [ ] Reminders with desktop notifications
- [ ] Tray icon and a global hotkey
- [ ] Iron Man-style HUD front-end

## License

MIT
