"""MkDocs hook: the Hub page (hub.md), built from outputs/hub.json at every docs build.

The docs workflow builds the site on every push that changes the hub and after every release, so the page always
lists what `nightskill hub` lists. Every app shows who taught it: the GitHub account whose pull request was
merged, with each tool they added.
"""

from __future__ import annotations

import html
import json
import shutil
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent.parent
REPO = "https://github.com/melih-unsal/nightskill"


def _e(value: Any) -> str:
    return html.escape(str(value or ""), quote=True)


def people(app: dict[str, Any]) -> list[dict[str, Any]]:
    """[{github, tools: [names]}], most tools first, from the tools' `by` and the app's contributors."""
    by: dict[str, list[str]] = {}
    for t in app.get("tools", []):
        for who in t.get("by", []):
            by.setdefault(who, []).append(t["name"])
    for c in app.get("contributors", []):
        by.setdefault(c["github"], [])
    return [{"github": g, "tools": ts} for g, ts in sorted(by.items(), key=lambda x: (-len(x[1]), x[0].lower()))]


def card(app: dict[str, Any]) -> str:
    tools = app.get("tools", [])
    who = people(app)
    text = " ".join([app["name"], app.get("title", ""), app.get("about", ""), app.get("kind", ""),
                     *[f"{t['name']} {t.get('description', '')}" for t in tools], *[p["github"] for p in who]])
    credit = ", ".join(
        f'<a href="https://github.com/{_e(p["github"])}" title="{_e(p["github"])}: '
        f'{len(p["tools"])} tools">@{_e(p["github"])}</a>' for p in who) or "nobody yet"
    tool_rows = "".join(
        f'<li><code>{_e(t["name"])}</code> {_e(t.get("description", ""))}'
        + (f' <span class="ns-hub-by">by {", ".join("@" + _e(b) for b in t.get("by", []))}</span>' if t.get("by") else "")
        + "</li>" for t in tools)
    meta = [f"{len(tools)} verified tools", _e(app.get("kind", "")), _e(app.get("platform", "")) if app.get("kind") != "web" else "",
            f"last verified {_e(day)}" if (day := app.get("verified_at") or app.get("learned_at") or "") else "",
            f"${float(app['cost_usd']):.2f} to learn" if app.get("cost_usd") else ""]
    return f"""<div class="ns-hub-card" data-text="{_e(text.lower())}">
<div class="ns-hub-head"><strong>{_e(app.get("title") or app["name"])}</strong> <span class="ns-hub-meta">{" | ".join(m for m in meta if m)}</span></div>
<p class="ns-hub-about">{_e(app.get("about", ""))}</p>
<pre class="ns-hub-cmd"><code>nightskill install {_e(app["name"])} --agent claude</code></pre>
<p class="ns-hub-credit">Taught by {credit} | <a href="{REPO}/tree/main/outputs/{_e(app["name"])}">files</a> | <a href="{REPO}/blob/main/outputs/{_e(app["name"])}/report.md">run report</a></p>
<details><summary>The tools</summary><ul>{tool_rows}</ul></details>
</div>"""


def leaderboard(apps: list[dict[str, Any]]) -> str:
    total: dict[str, dict[str, int]] = {}
    for a in apps:
        for p in people(a):
            row = total.setdefault(p["github"], {"tools": 0, "apps": 0})
            row["tools"] += len(p["tools"])
            row["apps"] += 1
    rows = sorted(total.items(), key=lambda x: (-x[1]["tools"], x[0].lower()))
    lines = ["| Contributor | Apps | Tools | Their merged pull requests |", "| --- | --- | --- | --- |"]
    for g, r in rows:
        lines.append(f"| [@{g}](https://github.com/{g}) | {r['apps']} | {r['tools']} | "
                     f"[merged pull requests]({REPO}/pulls?q=is%3Apr+is%3Amerged+author%3A{g}) |")
    return "\n".join(lines)


def page(index: dict[str, Any]) -> str:
    apps = sorted(index.get("apps", []), key=lambda a: (a.get("title") or a["name"]).lower())
    n_tools = sum(len(a.get("tools", [])) for a in apps)
    cards = "\n".join(card(a) for a in apps)
    text = f"""---
description: "Apps nightskill already learned: install their verified Agent Skills and MCP server with one command, and see who taught each one."
---

# Hub

{len(apps)} apps and {n_tools} verified tools that someone already learned with nightskill. Installing one needs
nothing but nightskill: no learning run, no model key.

```bash
pip install nightskill
nightskill install calculator --agent claude      # or codex, cursor, gemini, copilot, openclaw
```

`nightskill install` downloads the app's files from this repository (each one checked against its SHA-256), copies
its Agent Skills into the coding agent, installs what its MCP server needs and registers the server with the
agent. Then just ask your agent: the tools open a web app or a Linux desktop app in the background by themselves (on
Windows and macOS, desktop apps need `nightskill daemon` running). The same list is in the terminal:
`nightskill hub` and `nightskill hub search WORDS`.

<div class="ns-hub" data-ns-hub>
<input class="ns-hub-search" type="search" placeholder="Search apps, tools and contributors (word count, invoice, @name)" aria-label="Search the hub">
<p class="ns-hub-count" aria-live="polite"></p>
{cards}
</div>

## Who taught the hub

Every app here came from a merged pull request, and nightskill credits the person who opened it: their GitHub name
is on the app and on every tool they added, in `nightskill install` and on this page. So far everything was taught
by the project's author; the next names are yours.

{leaderboard(apps)}

## Add your app

Learn an app (`nightskill learn APP --lite`), then share it:

```bash
nightskill hub publish APP          # checks the files (no keys, no sessions), then opens a pull request
```

When the pull request is merged, the app is on this page after the next docs build, with your name on it.

<small>Built from [outputs/hub.json]({REPO}/blob/main/outputs/hub.json) ({_e(index.get("generated", ""))}).</small>
"""
    # An app's own labels may hold other characters ("Angle (\u00b0)"): as references they read the same.
    return text.encode("ascii", "xmlcharrefreplace").decode()


def on_files(files: Any, config: Any) -> Any:
    from mkdocs.structure.files import File

    path = ROOT / "outputs" / "hub.json"
    index = json.loads(path.read_text()) if path.exists() else {"apps": []}
    files.append(File.generated(config, "hub.md", content=page(index)))
    return files


def on_post_build(config: Any) -> None:
    """The files of the hub under /files/, where `nightskill install` and `nightskill demo` get them when GitHub is busy."""
    outputs, site = ROOT / "outputs", Path(config["site_dir"]) / "files"
    site.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(outputs / "hub.json", site / "hub.json")
    for app in json.loads((outputs / "hub.json").read_text())["apps"]:
        for f in app["files"]:
            to = site / app["name"] / f
            to.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(outputs / app["name"] / f, to)
