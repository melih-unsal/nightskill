"""Copy generated skills into Claude Code's skills folder. Only ever called on an explicit user request."""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Any

from nightskill.config import get_settings


def claude_skills_dir() -> Path:
    override = os.environ.get("NIGHTSKILL_CLAUDE_SKILLS_DIR")
    return Path(override).expanduser() if override else Path.home() / ".claude" / "skills"


def install(app: str, target: Path | None = None, prefix: str = "nightskill-") -> dict[str, Any]:
    src = get_settings().outputs_dir / app / "skills"
    if not src.exists():
        raise FileNotFoundError(f"No generated skills for {app!r} at {src}. Run a learning run first.")
    dest_root = (target or claude_skills_dir()).expanduser()
    if not dest_root.parent.exists():
        raise FileNotFoundError(f"{dest_root.parent} does not exist on this machine (is Claude Code installed here?)")
    dest_root.mkdir(parents=True, exist_ok=True)
    installed = []
    for d in sorted(p for p in src.iterdir() if (p / "SKILL.md").exists()):
        dest = dest_root / f"{prefix}{app}-{d.name}"
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(d, dest)
        installed.append(str(dest))
    return {"installed": installed, "target": str(dest_root)}
