"""Entry point: ``jarvis`` (text), ``jarvis --voice``, ``jarvis --once "what time is it"``."""

from __future__ import annotations

import argparse

from .assistant import Assistant
from .voice import (
    SpeechListener,
    SpeechSpeaker,
    TextListener,
    TextSpeaker,
    VoiceUnavailable,
)

BANNER = r"""
     ██╗ █████╗ ██████╗ ██╗   ██╗██╗███████╗
     ██║██╔══██╗██╔══██╗██║   ██║██║██╔════╝
     ██║███████║██████╔╝██║   ██║██║███████╗
██   ██║██╔══██║██╔══██╗╚██╗ ██╔╝██║╚════██║
╚█████╔╝██║  ██║██║  ██║ ╚████╔╝ ██║███████║
 ╚════╝ ╚═╝  ╚═╝╚═╝  ╚═╝  ╚═══╝  ╚═╝╚══════╝
        just a rather very intelligent system
"""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="jarvis", description="A modular desktop voice assistant")
    ap.add_argument("--voice", action="store_true", help="use microphone + text-to-speech")
    ap.add_argument("--wake-word", default=None, help='only respond after e.g. "jarvis"')
    ap.add_argument("--name", default="", help="what Jarvis should call you")
    ap.add_argument("--once", metavar="TEXT", help="handle one command and exit")
    ns = ap.parse_args(argv)

    assistant = Assistant(wake_word=ns.wake_word, user_name=ns.name)

    if ns.once:
        turn = assistant.handle(ns.once)
        TextSpeaker().say(turn.reply.text if turn else "(ignored: wake word not heard)")
        return 0

    listener, speaker = TextListener(), TextSpeaker()
    if ns.voice:
        try:
            listener, speaker = SpeechListener(), SpeechSpeaker()
        except VoiceUnavailable as exc:
            print(f"Voice unavailable ({exc}); falling back to text mode.")

    print(BANNER)
    speaker.say(assistant.handle("hello").reply.text)  # type: ignore[union-attr]
    while assistant.active:
        heard = listener.listen()
        if heard is None:
            break
        turn = assistant.handle(heard)
        if turn is not None:
            speaker.say(turn.reply.text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
