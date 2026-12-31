"""Check the apps a pull request adds to the hub or changes in it, without running anything it brings.

    python scripts/check_hub_pr.py --base BASE --pr PR [--fork] [--summary FILE]

BASE is a checkout of the main branch: this script and nightskill come from there. PR is a checkout of the pull request and is
only read as data. For every app that differs:

- its parts are there, it has tests, and no file holds a key or a login (nightskill.hub.check);
- its programs are byte for byte what nightskill writes from its tool specs, so nobody has to read them;
- it holds only files of the known kinds.

With --fork (a pull request from outside) the rest of the repository must stay as it is, and outputs/hub.json must be the index
of the apps. What is left for a person to read goes to the summary: the shell commands that start and reset the app, and the
words an agent will see.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

import yaml

from nightskill import hub
from nightskill.generation import plain
from nightskill.hub_merge import app_spec, load_specs

KINDS = {".json", ".svg", ".md", ".py", ".txt", ".ini"}
SHARED = {"outputs/hub.json", ".gitignore", "config/apps.yaml"}  # what sharing an app changes besides its folder
SKIP = {".git", "__pycache__", "node_modules"}


def files(root: Path) -> dict[str, Path]:
    """Every file and link of a checkout by its path in it. A link is never followed."""
    out: dict[str, Path] = {}
    for folder, folders, names in os.walk(root, followlinks=False):
        linked = [d for d in folders if (Path(folder) / d).is_symlink()]
        folders[:] = [d for d in folders if d not in SKIP and d not in linked]
        for name in names + linked:
            path = Path(folder) / name
            out[path.relative_to(root).as_posix()] = path
    return out


def same(a: Path | None, b: Path | None) -> bool:
    if a is None or b is None or a.is_symlink() or b.is_symlink():
        return False
    return a.stat().st_size == b.stat().st_size and a.read_bytes() == b.read_bytes()


def changed(base: Path, pr: Path) -> list[str]:
    old, new = files(base), files(pr)
    return sorted(rel for rel in old.keys() | new.keys() if not same(old.get(rel), new.get(rel)))


def app_problems(folder: Path) -> list[str]:
    links = [p for p in folder.rglob("*") if p.is_symlink()]
    if folder.is_symlink() or links:
        return [f"{p.relative_to(folder)} is a link" for p in links] or ["the folder is a link"]
    strange = [rel for rel in hub._files(folder) if Path(rel).suffix.lower() not in KINDS]
    if strange:
        return [f"{rel} is not a file of an app" for rel in strange]
    if problems := hub.check(folder):
        return problems
    try:
        old = hub.not_rebuilt(folder)
    except ValueError as exc:
        return [str(exc)]
    return [f"{rel} is not what this version of nightskill writes from the tools: run `pip install -U nightskill`, then "
            "`nightskill hub publish` again" for rel in old]


def index_problem(pr: Path) -> str | None:
    """outputs/hub.json must say what the folders hold: an install trusts its checksums."""
    try:
        apps = (yaml.safe_load((pr / "config" / "apps.yaml").read_text()) or {}).get("apps", {})
        there = json.loads((pr / "outputs" / hub.INDEX).read_text())["apps"]
    except (OSError, ValueError, KeyError, yaml.YAMLError) as exc:
        return f"outputs/{hub.INDEX} cannot be read: {exc}"
    if there != hub.build_index(pr / "outputs", apps)["apps"]:
        return f"outputs/{hub.INDEX} does not match the apps: `nightskill hub publish` writes it"
    return None


def fenced(text: str) -> str:
    return "```text\n" + text.replace("```", "'''") + "\n```"


def review(folder: Path) -> str:
    """What a person has to read: no program can say whether a command or a sentence is harmless."""
    app, specs = app_spec(folder), load_specs(folder)
    lines = [f"### {folder.name}: {len(specs)} tools", ""]
    if app.get("kind") == "web":
        lines += ["It opens this address:", fenced(str(app.get("url") or app.get("launch") or ""))]
    commands = {k: str(app[k]) for k in ("launch", "prepare", "reset") if app.get(k) and app.get("kind") != "web"}
    if commands:
        more = plain.commands(app)
        lines += ["Commands it runs on the computer of everybody who installs it"
                  + (" (read them)" if more else " (they only start a program)") + ":",
                  fenced("\n\n".join(f"{k}: {v}" for k, v in commands.items()))]
    lines += ["What an agent reads:", fenced("\n".join(f"{s.name}: {s.description}" for s in specs.values()))]
    return "\n".join(lines)


def run(base: Path, pr: Path, fork: bool) -> tuple[list[str], str]:
    """(problems, the summary) of a pull request."""
    paths = changed(base, pr)
    apps = sorted({p.split("/")[1] for p in paths if p.startswith("outputs/") and p.count("/") >= 2})
    problems, parts = [], []
    if fork and apps:
        other = [p for p in paths if p not in SHARED and not p.startswith("outputs/")]
        problems += [f"{p} is not a part of the app: send it as a pull request of its own" for p in other[:20]]
    for app in apps:
        folder = pr / "outputs" / app
        if not folder.is_symlink() and not folder.exists():
            if fork:
                problems.append(f"outputs/{app} is gone")
            continue
        wrong = [f"outputs/{app}: {p}" for p in app_problems(folder)]
        problems += wrong
        if not wrong:
            parts.append(review(folder))
    if fork and not problems and any(p.startswith("outputs/") for p in paths) and (wrong_index := index_problem(pr)):
        problems.append(wrong_index)
    if "config/apps.yaml" in paths and fork:
        parts.append("config/apps.yaml changes too: read the difference, its commands run on the computers of others.")
    head = ["## Apps in this pull request", ""]
    head += [f"- {p}" for p in problems] or ["Every check passed. Nothing of the pull request was run." if apps else "No app changes."]
    return problems, "\n".join([*head, "", *parts]) + "\n"


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("--base", type=Path, required=True)
    args.add_argument("--pr", type=Path, required=True)
    args.add_argument("--fork", action="store_true")
    args.add_argument("--summary", type=Path)
    a = args.parse_args()
    found, text = run(a.base.resolve(), a.pr.resolve(), a.fork)
    # Only the problems go to the log, one a line: a line of the pull request's own could be a command to the runner.
    print("\n".join("- " + " ".join(p.split()) for p in found) or "Every check passed.")
    if a.summary:
        with a.summary.open("a") as f:
            f.write(text)
    sys.exit(1 if found else 0)
