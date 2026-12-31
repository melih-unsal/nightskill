"""The skill hub: apps that were already learned, ready to install without running anything.

Every app under `outputs/` in the nightskill repository is a finished learning run: its MCP server, its
Agent Skills, the tests that verified them and the run report. `outputs/hub.json` lists them. A checkout
of the repository installs them from disk; a pip install downloads the files of one app from GitHub.

    nightskill hub                       list the apps
    nightskill hub search "spreadsheet"  the apps and tools that match
    nightskill install gimp              copy the skills, then register the MCP server (asks first)
    nightskill hub publish APP           share an app you learned: checked, then opened as a pull request

Every file of an app is listed in the index with its SHA-256, and a download is checked against it. The Python of a
downloaded app is not used: your nightskill writes the server and its tests again from the app's data (rebuild()).
"""

from __future__ import annotations

import contextlib

import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

import httpx

from nightskill.config import get_settings

UPSTREAM = "melih-unsal/nightskill"
RAW = f"https://raw.githubusercontent.com/{UPSTREAM}/main/outputs"
# The same files on the docs site (docs/hooks/hub_page.py puts them there), for when the first address is busy.
PAGES = "https://melih-unsal.github.io/nightskill/files"
INDEX = "hub.json"
# export: `nightskill export` writes it again; history: the earlier tools of this machine (`nightskill diff`);
# recordings: what someone typed while recording (the tool made from it is shared, its raw events are not)
_SKIP = {"__pycache__", ".pytest_cache", "export", "history", "recordings"}
# Files a generated server writes while it is used: what happened on one machine, never part of the app.
RUNTIME_FILES = {"failures.jsonl", "audit.jsonl", "calls.jsonl", "approvals.json", "policy.json", "health.json", ".coverage"}
MAX_FILE_BYTES = 10 * 1024 * 1024
SECRET_PATTERNS = [
    (re.compile(r"sk-ant-[A-Za-z0-9_\-]{20,}"), "an Anthropic API key"),
    (re.compile(r"\bsk-(proj-)?[A-Za-z0-9]{32,}"), "an OpenAI API key"),
    (re.compile(r"AIza[0-9A-Za-z_\-]{35}"), "a Google API key"),
    (re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "an AWS access key"),
    (re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}"), "a GitHub token"),
    (re.compile(r"xox[baprs]-[A-Za-z0-9-]{10,}"), "a Slack token"),
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"), "a private key"),
    (re.compile(r'"storage_state"\s*:\s*\{\s*"cookies"'), "a saved browser session"),
    (re.compile(r'"cookies"\s*:\s*\[\s*\{\s*"name"'), "browser cookies"),
]


def repo_outputs() -> Path | None:
    """outputs/ of the nightskill checkout this package runs from, if it is one."""
    here = Path(__file__).resolve().parent.parent / "outputs"
    return here if (here / INDEX).exists() else None


def _files(app_dir: Path) -> list[str]:
    return sorted(
        str(p.relative_to(app_dir)) for p in app_dir.rglob("*")
        if p.is_file() and not (set(p.relative_to(app_dir).parts) & _SKIP) and p.suffix != ".pyc"
        and p.name not in RUNTIME_FILES
    )


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _report_numbers(report: str) -> dict[str, Any]:
    out: dict[str, Any] = {}
    if m := re.search(r"Run cost: \$([\d.]+)", report):
        out["cost_usd"] = float(m.group(1))
    if m := re.search(r"App graph: (\d+) screens, (\d+) actions tried", report):
        out["screens"], out["actions"] = int(m.group(1)), int(m.group(2))
    if m := re.search(r"Run: `([^`]+)`", report):
        out["run_id"] = m.group(1)
    if m := re.search(r"Generated: (\S+)", report):
        out["learned_at"] = out["verified_at"] = m.group(1)[:10]
    if m := re.search(r"^- Last verified: (\d{4}-\d\d-\d\d)", report, re.M):
        out["verified_at"] = m.group(1)
    return out


def build_index(outputs: Path, apps: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    """The hub index of every learned app in `outputs`: what it is, its verified tools, what the run cost."""
    entries = []
    for d in sorted(p for p in outputs.iterdir() if (p / "mcp_server" / "tool_specs.json").exists()):
        specs = json.loads((d / "mcp_server" / "tool_specs.json").read_text())
        server = (d / "mcp_server" / "server.py").read_text()
        app = json.loads(json.loads(m.group(1))) if (m := re.search(r"^APP = json\.loads\((\".*\")\)$", server, re.M)) else {}
        app = {**(apps or {}).get(d.name, {}), **app}
        report = (d / "report.md").read_text() if (d / "report.md").exists() else ""
        people = contributors(d)
        by_tool: dict[str, list[str]] = {}
        for c in people:
            for t in c.get("tools", []):
                by_tool.setdefault(t, []).append(c["github"])
        entries.append({
            "name": d.name,
            "title": app.get("title", d.name),
            "kind": app.get("kind", "desktop"),
            "platform": "web" if app.get("kind") == "web" else app.get("platform", "linux"),
            "launch": app.get("url") or app.get("launch", ""),
            "about": " ".join((app.get("goal") or "").split())[:300],
            "tools": [{"name": s["name"], "description": s["description"],
                       **({"by": by_tool[s["name"]]} if s["name"] in by_tool else {})} for s in specs.values()],
            # The tools of theirs the app has now: contributors.json keeps the ones a later run did not ship too.
            "contributors": [{"github": c["github"], "tools": len([t for t in c.get("tools", []) if t in specs])}
                             for c in people],
            **_report_numbers(report),
            "files": (files := _files(d)),
            "sha256": {f: sha256(d / f) for f in files},
        })
    return {"generated": datetime.now(timezone.utc).isoformat(timespec="seconds"), "apps": entries}


def load_index() -> dict[str, Any]:
    local = repo_outputs()
    if local is not None:
        return json.loads((local / INDEX).read_text())
    with httpx.Client(timeout=30, follow_redirects=True) as c:
        return json.loads(_download(c, INDEX))


def entry(name: str, index: dict[str, Any] | None = None) -> dict[str, Any]:
    index = index or load_index()
    for e in index["apps"]:
        if e["name"] == name:
            return e
    known = ", ".join(e["name"] for e in index["apps"])
    raise KeyError(f"{name!r} is not in the hub. Learned apps: {known}")


TRIES = 6
BUSY = (429, 500, 502, 503, 504)


def _from_pages(c: httpx.Client, path: str, sha256: str) -> bytes | None:
    """The file from the docs site, None when it is not there or not the one the index lists (a site built a little earlier)."""
    try:
        r = c.get(f"{PAGES}/{path}")
    except httpx.HTTPError:
        return None
    return r.content if r.status_code == 200 and (not sha256 or hashlib.sha256(r.content).hexdigest() == sha256) else None


def _download(c: httpx.Client, path: str, sha256: str = "") -> bytes:
    """A file of the hub. GitHub answers 429 or 503 when it is busy, at bad times for every second file that its CDN does
    not hold: then the docs site has it too. When that has not, this waits and asks again, longer each time, about half a
    minute in all. ("Try again after 0 seconds", as the CDN can say, would be all tries in one second.)"""
    url = f"{RAW}/{path}"
    for i in range(TRIES):
        after, last = "", i == TRIES - 1
        try:
            r = c.get(url)
            if r.status_code not in BUSY:
                r.raise_for_status()
                if sha256 and hashlib.sha256(r.content).hexdigest() != sha256:
                    if (other := _from_pages(c, path, sha256)) is not None:
                        return other
                    raise ValueError(f"{path} does not match the hub's checksum: the download was changed on the way. "
                                     "Nothing of it was installed.")
                return r.content
            after = r.headers.get("retry-after", "")
        except (httpx.ReadError, httpx.RemoteProtocolError):  # it broke off on the way. (No internet is said at once.)
            r = None
            if last:
                raise
        if (other := _from_pages(c, path, sha256)) is not None:
            return other
        if last and r is not None:
            r.raise_for_status()
        if i == 0:
            print(f"{httpx.URL(url).host} is busy, trying again...", file=sys.stderr)
        time.sleep(max(2**i, min(float(after), 30) if after.isdigit() else 0))
    raise AssertionError("the last try returns or raises")


def fetch(name: str, dest_root: Path | None = None) -> Path:
    """The folder of a hub app on this machine: the checkout's own, or downloaded into the outputs dir."""
    e = entry(name)
    local = repo_outputs()
    if local is not None and (local / name).exists():
        return local / name
    dest = (dest_root or get_settings().outputs_dir) / name
    sums = e.get("sha256") or {}
    files: dict[str, bytes] = {}
    with httpx.Client(timeout=60, follow_redirects=True) as c:
        for rel in e["files"]:
            if ".." in Path(rel).parts or Path(rel).is_absolute() or "\\" in rel or ":" in rel:
                raise ValueError(f"the hub lists a file outside the app's folder: {rel}")
            files[rel] = _download(c, f"{name}/{rel}", sums.get(rel, ""))
    # Only when all are here, and the server last: a download that breaks off leaves no half app.
    with tempfile.TemporaryDirectory() as tmp:
        new = Path(tmp) / name
        for rel, content in files.items():
            (new / rel).parent.mkdir(parents=True, exist_ok=True)
            (new / rel).write_bytes(content)
        rebuild(new)
        for rel in sorted(_files(new), key=lambda f: Path(f).name == "server.py"):
            (dest / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(new / rel, dest / rel)
    return dest


def rebuild(app_dir: Path) -> None:
    """Writes the server, its tests and their requirements of a downloaded app again, from its tool specs. What came with
    it as a program is never run here: it was written on the computer of someone you do not know."""
    from pydantic import ValidationError

    from nightskill.generation.render import render_server
    from nightskill.hub_merge import _run_id, app_spec, load_specs

    try:
        app, specs = app_spec(app_dir), load_specs(app_dir)
    except ValidationError as exc:
        raise ValueError(f"{app_dir.name} was learned by a newer nightskill: pip install -U nightskill") from exc
    if app.get("name") != app_dir.name:
        raise ValueError(f"the hub's {app_dir.name} says it is {app.get('name')!r}")
    for f in [p for p in app_dir.rglob("*") if p.is_file() and p.suffix not in (".md", ".json", ".svg")]:
        f.unlink()
    render_server(app, list(specs.values()), _run_id(app_dir), root=app_dir)


BORN = re.compile(r"(?<=generated by nightskill )[\w.]+(?=\.$)|(?<= on )\d{4}-\d\d-\d\d(?=\. Do not edit by hand)", re.M)


def rebuilt(app_dir: Path, dest: Path) -> Path:
    """A copy of an app in `dest` whose programs this nightskill wrote again. It keeps the version and the day the app was
    learned with, which its server names."""
    copy = stage(app_dir, dest)
    server = copy / "mcp_server" / "server.py"
    born = BORN.findall(server.read_text())
    rebuild(copy)
    if len(born) == 2:
        server.write_text(BORN.sub(lambda m: born.pop(0), server.read_text(), count=2))
    return copy


def not_rebuilt(app_dir: Path) -> list[str]:
    """The programs of an app that are not what this nightskill writes from its data: written by hand, or by an older one."""
    with tempfile.TemporaryDirectory() as tmp:
        copy = rebuilt(app_dir, Path(tmp) / app_dir.name)
        there = {rel for d in (app_dir, copy) for rel in _files(d) if rel.startswith("mcp_server/") and not rel.endswith((".json", ".svg"))}
        return sorted(rel for rel in there if not (app_dir / rel).is_file() or not (copy / rel).is_file()
                      or (app_dir / rel).read_bytes() != (copy / rel).read_bytes())


# the MCP server's own needs ------------------------------------------------------------------------------------

# What a generated server needs to run (its tests need pytest too, which an install does not).
TEST_ONLY = {"pytest", "pytest-asyncio"}


def server_needs(app_dir: Path) -> list[str]:
    """The requirements of the app's MCP server, without the ones only its tests need."""
    req = app_dir / "mcp_server" / "requirements.txt"
    if not req.exists():
        return []
    out = []
    for line in req.read_text().splitlines():
        line = line.split("#", 1)[0].strip()
        name = re.split(r"[<>=!~\[;\s]", line, maxsplit=1)[0].lower() if line else ""
        if name and name not in TEST_ONLY:
            out.append(line)
    return out


def missing_needs(needs: list[str]) -> list[str]:
    """The requirements whose package this Python cannot import."""
    import importlib.util

    modules = {"fastmcp": "fastmcp", "httpx": "httpx", "mcp": "mcp"}
    missing = []
    for line in needs:
        name = re.split(r"[<>=!~\[;\s]", line, maxsplit=1)[0].lower()
        if importlib.util.find_spec(modules.get(name, name.replace("-", "_"))) is None:
            missing.append(line)
    return missing


# contributors ------------------------------------------------------------------------------------------------

CONTRIBUTORS = "contributors.json"


def contributors(app_dir: Path) -> list[dict[str, Any]]:
    """Who taught nightskill this app: [{"github", "tools": [names], "at"}], in the order they contributed."""
    path = app_dir / CONTRIBUTORS
    if not path.exists():
        return []
    try:
        data = json.loads(path.read_text())
    except ValueError:
        return []
    return [c for c in data.get("contributors", []) if isinstance(c, dict) and c.get("github")]


def credit(app_dir: Path, github: str, tools: list[str], note: str = "") -> list[dict[str, Any]]:
    """Adds `github` as a contributor of `tools` to the app's contributors.json (once per person; their tools are
    added to what they gave before). Returns the list."""
    people = contributors(app_dir)
    me = next((c for c in people if c["github"].lower() == github.lower()), None)
    if me is None:
        me = {"github": github, "tools": [], "at": datetime.now(timezone.utc).strftime("%Y-%m-%d")}
        people.append(me)
    me["tools"] = sorted(set(me.get("tools", [])) | set(tools))
    if note:
        me["note"] = note[:200]
    (app_dir / CONTRIBUTORS).write_text(json.dumps({"contributors": people}, indent=2) + "\n")
    return people


def thanks(entry: dict[str, Any], limit: int = 3) -> list[str]:
    """The lines that thank the people behind a hub app, for the terminal: "@ada: 4 tools (todo_add, ...)"."""
    by_person: dict[str, list[str]] = {}
    for t in entry.get("tools", []):
        for who in t.get("by", []):
            by_person.setdefault(who, []).append(t["name"])
    for c in entry.get("contributors", []):
        by_person.setdefault(c["github"], [])
    lines = []
    for who, tools in sorted(by_person.items(), key=lambda x: -len(x[1])):
        shown = ", ".join(tools[:limit]) + (", ..." if len(tools) > limit else "")
        lines.append(f"@{who}: {len(tools)} tool{'s' if len(tools) != 1 else ''}" + (f" ({shown})" if tools else ""))
    return lines


def leaderboard(index: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    """Everyone who contributed to the hub: [{"github", "apps", "tools"}], most tools first."""
    index = index or load_index()
    people: dict[str, dict[str, Any]] = {}
    for e in index["apps"]:
        for c in e.get("contributors", []):
            p = people.setdefault(c["github"], {"github": c["github"], "apps": [], "tools": 0})
            p["apps"].append(e["name"])
            p["tools"] += int(c.get("tools") or 0)
    return sorted(people.values(), key=lambda p: (-p["tools"], p["github"]))


# search ------------------------------------------------------------------------------------------------------


def _words(text: str) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", (text or "").lower().replace("_", " ")) if len(w) > 1}


def search(query: str, index: dict[str, Any] | None = None, limit: int = 10) -> list[dict[str, Any]]:
    """The hub apps that match, best first: {"app": entry, "score": float, "tools": [names of matching tools]}.

    An app's name or title counts most, then a tool's name, then a tool's description. A typo in the app's name
    still matches ("libreofice")."""
    from nightskill.resolve import score as name_score

    index = index or load_index()
    q = _words(query)
    out = []
    for e in index["apps"]:
        head = name_score(query, e["name"], {"title": e.get("title", "")})
        about = _words(e["name"].replace("-", " ")) | _words(e.get("title", ""))
        sc = 3.0 * head if head >= 0.75 else 0.0
        sc += 2.0 * len(q & about) / max(len(q), 1)
        sc += 1.0 * len(q & (_words(e.get("about", "")) - about)) / max(len(q), 1)
        tools = []
        for t in e.get("tools", []):
            tw = _words(t["name"]) | _words(t.get("description", ""))
            hits = len(q & tw)
            if hits:
                tools.append((hits + len(q & _words(t["name"])), t["name"]))
        if tools:
            sc += max(h for h, _ in tools) / max(len(q), 1)
        if sc > 0:
            out.append({"app": e, "score": round(sc, 3), "tools": [n for _, n in sorted(tools, key=lambda x: -x[0])]})
    return sorted(out, key=lambda r: -r["score"])[:limit]


# publish ------------------------------------------------------------------------------------------------------

REQUIRED = ("mcp_server/server.py", "mcp_server/tool_specs.json", "mcp_server/ns_runtime.py",
            "mcp_server/requirements.txt", "report.md")


def check(app_dir: Path) -> list[str]:
    """What keeps an app's folder out of the hub: missing parts, untested tools, secrets, huge files."""
    problems = [f"{rel} is missing" for rel in REQUIRED if not (app_dir / rel).exists()]
    if problems:
        return problems
    try:
        specs = json.loads((app_dir / "mcp_server" / "tool_specs.json").read_text())
    except ValueError as exc:
        return [f"mcp_server/tool_specs.json is not valid JSON: {exc}"]
    if not specs:
        problems.append("the app has no verified tools")
    if (app_dir / CONTRIBUTORS).exists():
        try:
            json.loads((app_dir / CONTRIBUTORS).read_text())
        except ValueError:
            problems.append(f"{CONTRIBUTORS} is not valid JSON")
    if not list((app_dir / "mcp_server" / "tests").glob("test_*.py")):
        problems.append("mcp_server/tests has no tests")
    skills = app_dir / "skills"
    if not skills.is_dir() or not list(skills.glob("*/SKILL.md")):
        problems.append("skills/ has no SKILL.md")
    from nightskill.generation.plain import folder_problems

    return problems + folder_problems(app_dir) + unshareable(app_dir)


def unshareable(folder: Path) -> list[str]:
    """The files of a folder that cannot be shared: huge ones, and those that hold a key or a login."""
    problems = []
    for rel in _files(folder):
        path = folder / rel
        if path.stat().st_size > MAX_FILE_BYTES:
            problems.append(f"{rel} is larger than {MAX_FILE_BYTES // (1024 * 1024)} MB")
            continue
        try:
            text = path.read_text(errors="ignore")
        except OSError:
            continue
        for pattern, what in SECRET_PATTERNS:
            if pattern.search(text):
                problems.append(f"{rel} holds {what}: remove it before sharing")
    return problems


def stage(app_dir: Path, dest: Path) -> Path:
    """A copy of the app's folder with only what the hub keeps (no caches, no logs of its use)."""
    if dest.exists():
        shutil.rmtree(dest)
    for rel in _files(app_dir):
        (dest / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(app_dir / rel, dest / rel)
    return dest


Runner = Callable[[list[str], Path | None], str]


def run_command(cmd: list[str], cwd: Path | None = None) -> str:
    done = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(f"`{' '.join(cmd[:3])}` failed: {(done.stderr or done.stdout).strip()[-400:]}")
    return done.stdout.strip()


def publish_needs(run: Runner = run_command) -> str:
    """What is missing on this computer to open the pull request, as something to do. "" when nothing is."""
    if not shutil.which("gh"):
        return "install the GitHub CLI from https://cli.github.com and log in with `gh auth login`"
    if not shutil.which("git"):
        return "install git"
    try:
        return "" if run(["gh", "api", "user", "--jq", ".login"], None).strip() else "log in with `gh auth login`"
    except RuntimeError:
        return "log in with `gh auth login`"


def allow_in_gitignore(clone: Path, app: str) -> None:
    """The hub's .gitignore hides the outputs of your own runs (outputs/*) and lists the apps it holds: one more."""
    ignore = clone / ".gitignore"
    if not ignore.exists():
        return
    lines = ignore.read_text().splitlines()
    if "outputs/*" not in lines or f"!outputs/{app}/" in lines:
        return
    at = max(i for i, ln in enumerate(lines) if ln == "outputs/*" or ln.startswith("!outputs/"))
    lines.insert(at + 1, f"!outputs/{app}/")
    ignore.write_text("\n".join(lines) + "\n")


def in_the_hub(target: Path, app_dir: Path, login: str) -> bool:
    """True when the hub's copy already holds every tool of `app_dir` as it is, with `login` named for each."""
    path = Path("mcp_server") / "tool_specs.json"
    if not (target / path).exists():
        return False
    held, new = (json.loads((d / path).read_text()) for d in (target, app_dir))
    mine = {t for c in contributors(target) if c["github"].lower() == login.lower() for t in c.get("tools", [])}
    return all(held.get(name) == spec for name, spec in new.items()) and set(new) <= mine


def publish(app: str, app_dir: Path, *, repo: str = UPSTREAM, run: Runner = run_command,
            workdir: Path | None = None, note: str = "", combine: Callable[[Path, Path], dict[str, Any]] | None = None,
            ) -> dict[str, Any]:
    """Opens a pull request that adds (or updates) `app` in the hub, from the user's own fork, with the GitHub CLI.

    Returns {"login", "branch", "url", "tools"}. The app's folder is checked first (check()); the hub's index is
    rebuilt in the pull request, so `nightskill hub` lists the app once it is merged. When the hub already has the
    app, `combine(hub_folder, new_folder)` merges the two (the hub keeps the tools of both); when that would change
    no tool, nothing is opened and "url" is empty."""
    problems = check(app_dir)
    if problems:
        raise ValueError("; ".join(problems))
    login = run(["gh", "api", "user", "--jq", ".login"], None).strip()
    if not login:
        raise RuntimeError("the GitHub CLI is not logged in")
    owner, name = repo.split("/", 1)
    own = login.lower() == owner.lower()  # the hub's owner opens the pull request from a branch of the hub itself
    if not own:  # REST calls only (`gh api`): they work where the GitHub CLI's other commands are not allowed
        run(["gh", "api", "-X", "POST", f"repos/{repo}/forks", "--silent"], None)
    tmp = Path(workdir or tempfile.mkdtemp(prefix="nightskill-publish-"))
    # The programs as this version writes them, also of an app learned with an older one: the hub takes no others.
    given, app_dir = app_dir, rebuilt(app_dir, tmp / "app" / app_dir.name)
    clone = tmp / "hub"
    run(["git", "clone", "--depth", "1", f"https://github.com/{repo}.git", str(clone)], None)
    branch = f"hub/{app}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    run(["git", "checkout", "-b", branch], clone)
    target = clone / "outputs" / app
    existed = target.exists()
    merged: dict[str, Any] = {}
    if existed and combine is not None and in_the_hub(target, given, login):
        held = sorted(json.loads((target / "mcp_server" / "tool_specs.json").read_text()))
        return {"login": login, "branch": "", "url": "", "tools": held, "updated": False, "merged": {}}
    if existed and combine is not None:
        merged = combine(target, app_dir)
    else:
        kept = contributors(target) if existed else []
        stage(app_dir, target)
        if kept:  # an update keeps the people who gave the earlier version
            (target / CONTRIBUTORS).write_text(json.dumps({"contributors": kept}, indent=2) + "\n")
    mine = merged.get("credit") or sorted(json.loads((app_dir / "mcp_server" / "tool_specs.json").read_text()))
    credit(target, login, mine, note)
    import yaml

    apps_yaml = clone / "config" / "apps.yaml"
    apps = (yaml.safe_load(apps_yaml.read_text()) or {}).get("apps", {}) if apps_yaml.exists() else {}
    (clone / "outputs" / INDEX).write_text(json.dumps(build_index(clone / "outputs", apps), indent=2) + "\n")
    tools = sorted(json.loads((target / "mcp_server" / "tool_specs.json").read_text()))
    allow_in_gitignore(clone, app)
    # -f: the hub's .gitignore hides outputs/*, all but the apps it lists, so a new app was left out of the commit
    run(["git", "add", "-A", "-f", f"outputs/{app}"], clone)
    run(["git", "add", "-A", "outputs"] + ([".gitignore"] if (clone / ".gitignore").exists() else []), clone)
    verb = "Update" if existed else "Add"
    run(["git", "-c", "user.name=" + login, "-c", f"user.email={login}@users.noreply.github.com", "commit", "-q", "-m",
         f"{verb} {app} in the hub: {len(tools)} verified tools"], clone)
    with contextlib.suppress(RuntimeError):  # git may already have its credentials (a credential helper, a proxy)
        run(["gh", "auth", "setup-git"], None)
    run(["git", "push", "-q", f"https://github.com/{owner if own else login}/{name}.git", f"HEAD:{branch}"], clone)
    body = (f"{verb}s **{app}** in the nightskill hub, learned and verified with nightskill.\n\n"
            f"Tools ({len(tools)}): " + ", ".join(f"`{t}`" for t in tools) + "\n\n"
            + (f"{note}\n\n" if note else "")
            + (f"Combined with the hub's copy: {merged.get('summary')}\n\n" if merged.get("summary") else "")
            + f"Contributed by @{login}. Opened with `nightskill hub publish`. The run report is in `outputs/{app}/report.md`.")
    url = run(["gh", "api", f"repos/{repo}/pulls", "-f", f"title={verb} {app} in the hub ({len(tools)} tools)",
               "-f", f"head={login}:{branch}", "-f", "base=main", "-f", f"body={body}", "--jq", ".html_url"],
              clone).strip()
    return {"login": login, "branch": branch, "url": url.splitlines()[-1] if url else "", "tools": tools,
            "updated": existed, "merged": merged}
