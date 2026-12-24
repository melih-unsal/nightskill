"""One skill for a whole app: when to use it, its main tools, and the MCP server they are on.

Most coding agents get a skill per tool. OpenClaw lists every skill it finds in the agent's prompt, so an app with 135
tools would fill it: there an app is one skill, and the MCP server says the rest about each tool.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

MAX_TOOLS = 20  # the tools listed with their description; the MCP server lists the others
MAX_DESCRIPTION = 600  # it is in the agent's prompt all the time


def app_of(app_dir: Path) -> dict[str, Any]:
    """The app's own settings, as the generated server has them."""
    server = (app_dir / "mcp_server" / "server.py").read_text(encoding="utf-8")
    m = re.search(r'^APP = json\.loads\((".*")\)$', server, re.M)
    return json.loads(json.loads(m.group(1))) if m else {"name": app_dir.name}


def specs_of(app_dir: Path) -> list[dict[str, Any]]:
    return list(json.loads((app_dir / "mcp_server" / "tool_specs.json").read_text(encoding="utf-8")).values())


def skill_name(app: str) -> str:
    """The skill's name and folder: the name of the MCP server, so the two are found together."""
    return re.sub(r"-+", "-", re.sub(r"[^a-z0-9]+", "-", f"nightskill-{app}".lower())).strip("-")[:64]


def main_tools(specs: list[dict[str, Any]], limit: int = MAX_TOOLS) -> list[dict[str, Any]]:
    """The tools worth naming first: those that take arguments do more than press one menu item."""
    return sorted(specs, key=lambda s: not s.get("params"))[:limit]


def first_sentence(text: str) -> str:
    return re.split(r"(?<=[.!?])\s", " ".join(text.split()), maxsplit=1)[0].rstrip(".")


def plain_name(tool: str, app: str) -> str:
    """homebank_list_payees -> list payees"""
    prefix = re.sub(r"[^a-z0-9]+", "_", app.lower()) + "_"
    return (tool[len(prefix):] if tool.startswith(prefix) else tool).replace("_", " ")


def description(app_dir: Path) -> str:
    """When to use the skill, in one paragraph: what the agent sees before it opens the skill."""
    app, specs = app_of(app_dir), specs_of(app_dir)
    title = app.get("title") or app_dir.name
    text = f"Use {title} through {len(specs)} tools tested on the real app. Use when the user asks for something in {title}"
    names: list[str] = []
    for s in main_tools(specs, len(specs)):
        name = plain_name(s["name"], app_dir.name)
        if len(text) + len(": ") + len(", ".join([*names, name])) + 1 > MAX_DESCRIPTION:
            break
        names.append(name)
    return f"{text}: {', '.join(names)}." if names else f"{text}."


def tool_lines(app_dir: Path) -> list[str]:
    specs = specs_of(app_dir)
    shown = main_tools(specs)
    lines = []
    for s in shown:
        args = ", ".join(p["name"] for p in s.get("params", []))
        lines.append(f"- `{s['name']}`" + (f" ({args})" if args else "") + f": {first_sentence(s['description'])}")
    if len(specs) > len(shown):
        lines.append(f"- and {len(specs) - len(shown)} more: the MCP server lists them all")
    return lines


def frontmatter(app_dir: Path, extra: str = "") -> str:
    # A JSON string is a YAML string too, whatever the description holds.
    return (f"---\nname: {skill_name(app_dir.name)}\ndescription: {json.dumps(description(app_dir), ensure_ascii=False)}\n"
            f"{extra}---\n")


def usage(app_dir: Path) -> str:
    """The part of the skill that says how to use the tools, the same wherever the skill goes."""
    title, server = app_of(app_dir).get("title") or app_dir.name, skill_name(app_dir.name)
    tools = "\n".join(tool_lines(app_dir))
    return f"""## When to use it

When the user wants something read or done in {title}. Call the tools instead of clicking through the app's window or
editing its files.

## Tools

They are on the `{server}` MCP server; your tool list may show them with the server's name in front
(`{server}__...`).

{tools}

## How they behave

- Nothing has to be started first. The first call opens {title} by itself, so it can take up to a minute; the next ones
  are faster. The app stays open between calls.
- Call them one after the other: they all use the same window.
- Every tool returns what the app shows after it ran. Report that, not what you expected.
- When a tool fails, its error says what to do. Do not repeat the same call more than once.
- If the tools are missing, the server is not connected: `nightskill install {app_dir.name} --agent openclaw`.
"""


def render(app_dir: Path) -> str:
    title = app_of(app_dir).get("title") or app_dir.name
    return (frontmatter(app_dir) + f"\n# {title}\n\nLearned automatically by nightskill from {title}, and tested on the real app.\n\n"
            + usage(app_dir))


def write(app_dir: Path, dest_root: Path) -> Path:
    folder = dest_root / skill_name(app_dir.name)
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "SKILL.md").write_text(render(app_dir), encoding="utf-8")
    return folder
