"""One app as a skill folder for ClawHub, the skill registry of OpenClaw (docs.openclaw.ai/clawhub/skill-format).

The skill holds no code: it says which programs it needs, how to install nightskill and the app's tools, and how to use
them. Nothing is published here.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

from nightskill.agents.research import launch_program
from nightskill.generation import app_skill

HOMEPAGE = "https://github.com/melih-unsal/nightskill"


def verified_at(app_dir: Path) -> str:
    """The day the app's tools last passed their tests, as the hub has it: YYYY-MM-DD, or "" when unknown."""
    from nightskill import hub

    report = app_dir / "report.md"
    return hub._report_numbers(report.read_text(encoding="utf-8")).get("verified_at", "") if report.exists() else ""


def version(day: str) -> str:
    """ClawHub wants a semantic version: 2026-12-04 is 2026.12.4, so newly tested tools are a newer version."""
    return ".".join(str(int(n)) for n in day.split("-")) if day else "0.0.1"


def programs(app: dict[str, Any]) -> list[str]:
    """Every program that has to be installed: nightskill, the app, and what its private desktop is made of."""
    from nightskill.private_desktop import PROGRAMS

    if app.get("kind") == "web":
        return ["nightskill"]
    own = Path(launch_program(str(app.get("launch") or ""), str(app.get("process") or ""))).name
    return ["nightskill", *([own] if own else []), *PROGRAMS]


def metadata(app_dir: Path) -> str:
    """The lines of the frontmatter only ClawHub reads. No environment variable is needed, so none is declared."""
    app = app_skill.app_of(app_dir)
    needs: dict[str, Any] = {"requires": {"bins": programs(app)}, "homepage": HOMEPAGE}
    if app.get("kind") != "web":
        needs["os"] = ["linux"]  # where the tools were tested, and the only system with a private desktop
    return f"version: {version(verified_at(app_dir))}\nmetadata: {json.dumps({'openclaw': needs})}\n"


def setup(app_dir: Path) -> str:
    from nightskill.private_desktop import APT

    app = app_skill.app_of(app_dir)
    title = app.get("title") or app_dir.name
    desktop = app.get("kind") != "web"
    first = f"""{title} itself has to be installed. The tools run it
on a private desktop, so it does not take over the screen; that needs a few system packages (these are the names on Debian
and Ubuntu):

```bash
{APT}
```

Then install""" if desktop else "Install"
    return f"""## Set up, once

Ask the user before installing anything. {first} nightskill, and with it the tools for this app:

```bash
pipx install "nightskill[demo]"
nightskill install {app_dir.name} --agent openclaw
```

The second command downloads the tools from the nightskill repository ({HOMEPAGE}),
checks each file against the checksum listed there, and adds the MCP server `{app_skill.skill_name(app_dir.name)}` to OpenClaw. To undo it:
`openclaw mcp unset {app_skill.skill_name(app_dir.name)}`. The tools need no API key and call no model.
"""


def render(app_dir: Path) -> str:
    app = app_skill.app_of(app_dir)
    title, day, count = app.get("title") or app_dir.name, verified_at(app_dir), len(app_skill.specs_of(app_dir))
    return (app_skill.frontmatter(app_dir, metadata(app_dir))
            + f"\n# {title}\n\n{count} tools for {title}, learned by [nightskill]({HOMEPAGE}) and tested on the real app"
            + (f". Last verified: {day}.\n\n" if day else ".\n\n") + setup(app_dir) + "\n" + app_skill.usage(app_dir))


def write(app_dir: Path, dest_root: Path) -> Path:
    """Writes the skill folder and returns it. ValueError when a file in it holds a key or a login."""
    from nightskill import hub

    folder = dest_root / app_skill.skill_name(app_dir.name)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "SKILL.md").write_text(render(app_dir), encoding="utf-8")
    if problems := hub.unshareable(folder):
        shutil.rmtree(folder)
        raise ValueError("nothing was written: " + "; ".join(problems))
    return folder
