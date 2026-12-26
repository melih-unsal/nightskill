"""Where Studio keeps things: ~/.nightskill, also for the agents that start it from another folder."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any


def settle() -> None:
    """Before anything reads the settings: the data folder is the same one for the app and for every agent."""
    os.environ.setdefault("NIGHTSKILL_DATA_DIR", str(Path.home() / ".nightskill"))


def folder() -> Path:
    from nightskill.jobs import home

    path = home() / "studio"
    path.mkdir(parents=True, exist_ok=True)
    return path


def write(file: Path, text: str) -> None:
    """In one go and readable by you alone: whoever reads it at the same time gets the old or the new one."""
    file.parent.mkdir(parents=True, exist_ok=True)
    tmp = file.with_name(f".{file.name}.{os.getpid()}")
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(text)
    os.replace(tmp, file)


def read_json(file: Path, other: Any) -> Any:
    try:
        return json.loads(file.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return other


def add_line(file: Path, entry: dict[str, Any]) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    with os.fdopen(os.open(file, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def lines(file: Path) -> list[dict[str, Any]]:
    out = []
    try:
        text = file.read_text(encoding="utf-8")
    except OSError:
        return []
    for line in text.splitlines():
        try:
            out.append(json.loads(line))
        except ValueError:
            continue  # cut off when the computer went off
    return out
