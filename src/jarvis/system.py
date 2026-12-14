"""Operating-system actions behind an interface, so skills stay testable.

``LocalSystem`` does the real work (browser, apps, shutdown) on Windows, macOS
and Linux. Tests swap in ``RecordingSystem``, which only records calls.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
import webbrowser
from typing import Protocol
from urllib.parse import quote_plus

SITES = {
    "google": "https://www.google.com",
    "youtube": "https://www.youtube.com",
    "gmail": "https://mail.google.com",
    "github": "https://github.com",
    "stackoverflow": "https://stackoverflow.com",
    "stack overflow": "https://stackoverflow.com",
    "wikipedia": "https://www.wikipedia.org",
    "chatgpt": "https://chat.openai.com",
    "claude": "https://claude.ai",
    "maps": "https://maps.google.com",
    "linkedin": "https://www.linkedin.com",
    "twitter": "https://x.com",
    "netflix": "https://www.netflix.com",
    "spotify": "https://open.spotify.com",
}

# spoken name -> command per platform
APPS = {
    "notepad": {"Windows": "notepad", "Darwin": "TextEdit", "Linux": "gedit"},
    "calculator": {"Windows": "calc", "Darwin": "Calculator", "Linux": "gnome-calculator"},
    "file explorer": {"Windows": "explorer", "Darwin": "Finder", "Linux": "nautilus"},
    "files": {"Windows": "explorer", "Darwin": "Finder", "Linux": "nautilus"},
    "terminal": {"Windows": "cmd", "Darwin": "Terminal", "Linux": "gnome-terminal"},
    "command prompt": {"Windows": "cmd", "Darwin": "Terminal", "Linux": "gnome-terminal"},
    "vs code": {"Windows": "code", "Darwin": "Visual Studio Code", "Linux": "code"},
    "vscode": {"Windows": "code", "Darwin": "Visual Studio Code", "Linux": "code"},
    "chrome": {"Windows": "chrome", "Darwin": "Google Chrome", "Linux": "google-chrome"},
    "paint": {"Windows": "mspaint", "Darwin": "Preview", "Linux": "gimp"},
    "settings": {
        "Windows": "ms-settings:",
        "Darwin": "System Settings",
        "Linux": "gnome-control-center",
    },
    "task manager": {
        "Windows": "taskmgr",
        "Darwin": "Activity Monitor",
        "Linux": "gnome-system-monitor",
    },
}


def resolve_site(name: str) -> str:
    n = name.lower().strip()
    if n in SITES:
        return SITES[n]
    if "." in n and " " not in n:
        return n if n.startswith(("http://", "https://")) else f"https://{n}"
    return f"https://www.google.com/search?q={quote_plus(name)}"


class System(Protocol):
    def open_url(self, url: str) -> None: ...
    def open_app(self, name: str) -> bool: ...
    def power(self, action: str) -> None: ...
    def info(self) -> dict[str, str]: ...


class LocalSystem:
    def __init__(self) -> None:
        self.os = platform.system()

    def open_url(self, url: str) -> None:
        webbrowser.open(url)

    def open_app(self, name: str) -> bool:
        cmd = APPS.get(name.lower(), {}).get(self.os, name)
        try:
            if self.os == "Windows":
                if cmd.endswith(":"):
                    os.startfile(cmd)  # type: ignore[attr-defined]  # ms-settings: URI
                else:
                    subprocess.Popen(["cmd", "/c", "start", "", cmd], shell=False)
            elif self.os == "Darwin":
                subprocess.Popen(["open", "-a", cmd])
            else:
                exe = shutil.which(cmd)
                if exe is None:
                    return False
                subprocess.Popen([exe], start_new_session=True)
            return True
        except OSError:
            return False

    def power(self, action: str) -> None:
        commands = {
            "Windows": {
                "shutdown": ["shutdown", "/s", "/t", "5"],
                "restart": ["shutdown", "/r", "/t", "5"],
                "lock": ["rundll32.exe", "user32.dll,LockWorkStation"],
            },
            "Darwin": {
                "shutdown": ["osascript", "-e", 'tell app "System Events" to shut down'],
                "restart": ["osascript", "-e", 'tell app "System Events" to restart'],
                "lock": ["pmset", "displaysleepnow"],
            },
            "Linux": {
                "shutdown": ["systemctl", "poweroff"],
                "restart": ["systemctl", "reboot"],
                "lock": ["loginctl", "lock-session"],
            },
        }
        cmd = commands.get(self.os, {}).get(action)
        if cmd is None:
            raise ValueError(f"unsupported power action {action!r} on {self.os}")
        subprocess.Popen(cmd)

    def info(self) -> dict[str, str]:
        out = {
            "os": f"{platform.system()} {platform.release()}",
            "python": sys.version.split()[0],
            "cpu cores": str(os.cpu_count()),
        }
        try:
            import psutil  # optional

            out["cpu"] = f"{psutil.cpu_percent(interval=0.2):.0f}%"
            vm = psutil.virtual_memory()
            out["memory"] = f"{vm.percent:.0f}% of {vm.total / 2**30:.1f} GB"
            bat = psutil.sensors_battery()
            if bat is not None:
                out["battery"] = f"{bat.percent:.0f}%" + (
                    " (charging)" if bat.power_plugged else ""
                )
        except ImportError:
            pass
        return out


class RecordingSystem:
    """Test double: records every action instead of performing it."""

    def __init__(self, known_apps: set[str] | None = None) -> None:
        self.calls: list[tuple[str, str]] = []
        self.known_apps = known_apps if known_apps is not None else set(APPS)

    def open_url(self, url: str) -> None:
        self.calls.append(("open_url", url))

    def open_app(self, name: str) -> bool:
        self.calls.append(("open_app", name))
        return name.lower() in self.known_apps

    def power(self, action: str) -> None:
        self.calls.append(("power", action))

    def info(self) -> dict[str, str]:
        return {"os": "TestOS 1.0", "python": "3.x"}
