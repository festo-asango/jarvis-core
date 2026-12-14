"""Persistent notes, stored as JSON in the user's home directory."""

from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path


def default_home() -> Path:
    return Path(os.environ.get("JARVIS_HOME", Path.home() / ".jarvis"))


@dataclass
class Note:
    text: str
    created: str


class NoteStore:
    def __init__(self, path: str | os.PathLike[str] | None = None) -> None:
        self.path = Path(path) if path else default_home() / "notes.json"
        self._notes: list[Note] = self._load()

    def _load(self) -> list[Note]:
        if not self.path.exists():
            return []
        try:
            return [Note(**n) for n in json.loads(self.path.read_text(encoding="utf-8"))]
        except (json.JSONDecodeError, TypeError):
            return []

    def _save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps([asdict(n) for n in self._notes], indent=2), encoding="utf-8")
        os.replace(tmp, self.path)

    def add(self, text: str) -> Note:
        note = Note(text=text, created=datetime.now().isoformat(timespec="seconds"))
        self._notes.append(note)
        self._save()
        return note

    def all(self) -> list[Note]:
        return list(self._notes)

    def clear(self) -> int:
        n = len(self._notes)
        self._notes = []
        self._save()
        return n
