"""Input/output backends. Voice support is optional and degrades gracefully.

Install the extras for speech: ``pip install "jarvis-core[voice]"``
(``SpeechRecognition``, ``pyttsx3``, ``PyAudio``).
"""

from __future__ import annotations

import sys
from typing import Protocol


class Listener(Protocol):
    def listen(self) -> str | None: ...


class Speaker(Protocol):
    def say(self, text: str) -> None: ...


class TextListener:
    def __init__(self, prompt: str = "you > ") -> None:
        self.prompt = prompt

    def listen(self) -> str | None:
        try:
            return input(self.prompt)
        except EOFError:
            return None


class TextSpeaker:
    CYAN, RESET = "\033[36m", "\033[0m"

    def __init__(self, color: bool | None = None) -> None:
        self.color = sys.stdout.isatty() if color is None else color

    def say(self, text: str) -> None:
        prefix = f"{self.CYAN}jarvis >{self.RESET}" if self.color else "jarvis >"
        print(f"{prefix} {text}")


class VoiceUnavailable(RuntimeError):
    pass


class SpeechListener:
    """Microphone input via the ``SpeechRecognition`` package (Google Web Speech by default)."""

    def __init__(self, energy_threshold: int = 300, phrase_time_limit: float = 8.0) -> None:
        try:
            import speech_recognition as sr
        except ImportError as exc:
            raise VoiceUnavailable("pip install SpeechRecognition PyAudio") from exc
        self.sr = sr
        self.recognizer = sr.Recognizer()
        self.recognizer.energy_threshold = energy_threshold
        self.recognizer.dynamic_energy_threshold = True
        self.phrase_time_limit = phrase_time_limit
        self.mic = sr.Microphone()
        with self.mic as source:
            self.recognizer.adjust_for_ambient_noise(source, duration=0.5)

    def listen(self) -> str | None:
        with self.mic as source:
            try:
                audio = self.recognizer.listen(
                    source, timeout=10, phrase_time_limit=self.phrase_time_limit
                )
            except self.sr.WaitTimeoutError:
                return ""
        try:
            return self.recognizer.recognize_google(audio)
        except (self.sr.UnknownValueError, self.sr.RequestError):
            return ""


class SpeechSpeaker:
    """Offline text-to-speech via ``pyttsx3`` (SAPI5 on Windows, NSSpeech on macOS)."""

    def __init__(self, rate: int = 185, echo: bool = True) -> None:
        try:
            import pyttsx3
        except ImportError as exc:
            raise VoiceUnavailable("pip install pyttsx3") from exc
        self.engine = pyttsx3.init()
        self.engine.setProperty("rate", rate)
        voices = self.engine.getProperty("voices") or []
        male = [v for v in voices if "david" in v.name.lower() or "daniel" in v.name.lower()]
        if male:  # a Jarvis-ish voice where the OS has one
            self.engine.setProperty("voice", male[0].id)
        self.echo = TextSpeaker() if echo else None

    def say(self, text: str) -> None:
        if self.echo:
            self.echo.say(text)
        self.engine.say(text)
        self.engine.runAndWait()
