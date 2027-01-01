"""A job that comes back in a git project becomes a script: a release, a version bump, one more example, a new text.

Claude Code keeps its sessions on this computer. When a request ended in a commit, and the history of the project has one like it
already, a small model writes a script of it, once. The script is then tried on copies of the project as it was before: with the
same values it has to make the same commit as the agent, file for file, and with other values the same one with those in it. Only
then it is kept and offered to the agent as a tool. A run needs no model, and when it fails the project is put back as it was.
"""

from __future__ import annotations

import ast
import asyncio
import contextlib
import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field, field_validator

COMPUTED = 40  # characters of a number, a code or a date that follows from the inputs
WORDED = 300  # characters of a text that the agent words anew each time
RESULT = 700  # characters of the start and of the end of what a command said
TRIES = 4
RUN_S = 600.0
SHOWN = 45000  # characters of the steps a model reads
CHANGE = 120_000  # a longer change is no job of this kind
MODULES = ("collections", "datetime", "difflib", "fnmatch", "glob", "hashlib", "itertools", "json", "os", "pathlib", "re", "shutil", "string", "subprocess", "sys", "tempfile", "textwrap")
PACKAGES = {".venv", "venv", "node_modules", "vendor"}
AWAY = {"curl", "wget", "ssh", "scp", "sftp", "rsync", "ftp", "nc", "telnet", "gh", "glab", "hub", "twine", "docker", "podman", "kubectl", "helm",
        "terraform", "aws", "gcloud", "az", "heroku", "vercel", "netlify", "fly", "firebase", "sudo", "su", "doas", "bash", "sh", "zsh", "fish",
        "cmd", "powershell", "pwsh", "eval", "xargs", "env"}
AWAY_WORD = re.compile(r"^(push|publish|deploy|upload|login|send-email|remote|fetch|pull|clone|config|clean|gc|filter-branch)$")
INSTALLS = re.compile(r"^(install|i|ci|add|sync|update|upgrade)$")
OS_CALLS = {"system", "popen", "fork", "forkpty", "kill", "killpg", "chmod", "chown", "link", "symlink", "putenv", "startfile"}
NOW = re.compile(r"\b\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d)?(\.\d+)?(Z|[+-]\d\d:?\d\d)?")  # a time of day is never the same again
LINE = re.compile(r"([-=~^*#+])\1{2,}")  # under a heading
WHO = re.compile(r"GIT_(AUTHOR|COMMITTER)_(NAME|EMAIL)$")  # in whose name a commit is made
HASH = re.compile(r"\b[0-9a-f]{32,128}\b|\bsha\d{3}-[\w+/=]{40,}")  # made from a file, so it is another one when the file is
SIGNED = re.compile(r"(?im)^\W*(co-authored-by|claude-session|generated (with|by)\b).*$")


class ProjectJobError(ValueError):
    """The job cannot be made or run; the text says why."""


@dataclass
class ProjectJob:
    name: str
    description: str
    root: str  # the project
    inputs: dict[str, dict[str, str]]  # {name: {"description", "example"}}
    script: str
    saved: str = ""
    commit: str = ""  # what it was learned from
    files: list[str] = field(default_factory=list)  # what it changed then

    def as_dict(self) -> dict[str, Any]:
        return {"kind": "project", **asdict(self)}


# Keeping it --------------------------------------------------------------------------------------------------------


class _Yaml(yaml.SafeDumper):
    """The script as lines of text that a person can read and change."""


_Yaml.add_representer(str, lambda d, s: d.represent_scalar("tag:yaml.org,2002:str", s, style="|" if "\n" in s else None))


def save(job: ProjectJob) -> Path:
    from nightskill import jobs

    file = jobs.path(job.name)
    file.parent.mkdir(parents=True, exist_ok=True)
    tmp = file.with_name(f".{file.name}.{os.getpid()}")
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        yaml.dump(job.as_dict(), f, Dumper=_Yaml, sort_keys=False, allow_unicode=True, width=130)
    os.replace(tmp, file)
    return file


def load(name: str) -> ProjectJob | None:
    """The job of that name when it is one in a project."""
    from nightskill import jobs

    try:
        data = yaml.safe_load(jobs.path(name).read_text(encoding="utf-8"))
        if not isinstance(data, dict) or data.pop("kind", "") != "project":
            return None
        return ProjectJob(**data)
    except (OSError, jobs.JobError):
        return None
    except (yaml.YAMLError, TypeError) as exc:
        raise ProjectJobError(f"{jobs.path(name)} is not a job: {str(exc).splitlines()[0]}") from None


def of_project(folder: Path) -> dict[str, ProjectJob]:
    """The jobs of the project that a folder is in."""
    from nightskill import jobs

    here, out = common(folder), {}
    for name in jobs.names() if here else []:
        with contextlib.suppress(ProjectJobError):
            if (job := load(name)) and common(Path(job.root)) == here:
                out[name] = job
    return out


def tool_text(job: ProjectJob) -> str:
    """What an agent reads about it."""
    more = f" and {len(job.files) - 12} more" if len(job.files) > 12 else ""
    return (f"{job.description} Done in this project before, and tested on copies of it: it finds all the places itself and made the same commit, file for "
            f"file. Then it changed {', '.join(job.files[:12])}{more}. When it fails, the project is put back as it was. It sends nothing away: pushing is left to you.")


def command(job: ProjectJob) -> str:
    import shlex

    return " ".join(["nightskill", "run", job.name, *(f"{n}={shlex.quote(v['example'])}" for n, v in job.inputs.items())])


# Git ---------------------------------------------------------------------------------------------------------------


def git(where: Path | str, *args: str, ok: bool = False) -> str:
    """What git says. `ok`: an error is an empty answer."""
    try:
        done = subprocess.run(["git", "-C", str(where), *args], capture_output=True, stdin=subprocess.DEVNULL, timeout=120)
    except (OSError, subprocess.TimeoutExpired) as exc:
        if ok:
            return ""
        raise ProjectJobError(f"git {args[0]}: {exc}") from None
    if done.returncode and not ok:
        raise ProjectJobError(f"git {args[0]}: {done.stderr.decode(errors='replace').strip()[:300]}")
    return "" if done.returncode else done.stdout.decode("utf-8", "replace")


def top(folder: Path | str) -> Path | None:
    said = git(folder, "rev-parse", "--show-toplevel", ok=True).strip() if Path(folder).is_dir() else ""
    return Path(said) if said else None


def common(folder: Path | str) -> Path | None:
    """What a project and its worktrees have in common."""
    said = git(folder, "rev-parse", "--git-common-dir", ok=True).strip() if Path(folder).is_dir() else ""
    return (Path(folder) / said).resolve() if said else None


@dataclass
class Commit:
    id: str
    parents: list[str]
    at: float
    by: str
    subject: str
    files: list[str] = field(default_factory=list)


def history(root: Path, last: int = 1000) -> list[Commit]:
    """The newest commits of all branches here, the newest first."""
    said = git(root, "log", "--branches", "HEAD", f"-{last}", "--date-order", "--no-renames", "--name-only",
               "--format=%x01%H%x02%P%x02%ct%x02%an%x02%s%x02", ok=True)
    out = []
    for one in said.split("\x01")[1:]:
        id_, parents, at, by, subject, files = one.split("\x02")
        out.append(Commit(id_, parents.split(), float(at), by, subject, [f for f in files.split("\n") if f]))
    return out


# What the agent did ------------------------------------------------------------------------------------------------


@dataclass
class Work:
    """Something the agent was asked in a project, and did."""

    session: str
    asked: str
    cwd: str = ""
    steps: list[tuple[str, dict[str, Any], str]] = field(default_factory=list)  # tool, input, result
    answer: str = ""
    began: float = 0.0
    ended: float = 0.0
    done: bool = False
    reply: str = ""

    @property
    def commits(self) -> bool:
        return any("git" in c and "commit" in c for c in self.commands())

    def commands(self) -> list[str]:
        return [str(i.get("command", "")) for name, i, _ in self.steps if name in ("Bash", "PowerShell")]


def _ends(text: str) -> str:
    return text if len(text) <= 2 * RESULT else f"{text[:RESULT]}\n...\n{text[-RESULT:]}"


def works(file: Path) -> list[Work]:
    """The requests of a Claude Code session that ended in a commit."""
    from nightskill.watch import _said, _stamp, entries

    out: list[Work] = []
    waits: dict[str, tuple[str, dict[str, Any]]] = {}
    for entry in entries(file):
        message = entry.get("message") or {}
        content, at = message.get("content"), _stamp(entry.get("timestamp") or "")
        if entry.get("isMeta") or entry.get("isSidechain"):
            continue
        if entry["type"] == "user":
            typed = [p["text"] for p in content if isinstance(p, dict) and p.get("type") == "text"] if isinstance(content, list) else [content or ""]
            if text := "\n".join(typed).strip():
                if out and out[-1].done and out[-1].steps and not out[-1].reply and not text.startswith("<"):
                    out[-1].reply = text
                if out and not out[-1].commits:
                    out.pop()
                out.append(Work(file.stem, text, entry.get("cwd") or "", began=at, ended=at))
        if not out or not isinstance(content, list):
            continue
        now = out[-1]
        for part in content:
            kind = part.get("type") if isinstance(part, dict) else ""
            if kind == "text" and entry["type"] == "assistant":
                now.answer, now.ended, now.done = part["text"], at, message.get("stop_reason") != "tool_use"
            elif kind == "tool_use":
                now.done = False
                waits[part["id"]] = (part["name"], part.get("input") or {})
            elif kind == "tool_result" and part.get("tool_use_id") in waits:
                now.steps.append((*waits.pop(part["tool_use_id"]), _ends(_said(part.get("content")))))
    return [w for w in out if w.commits]


def _words(subject: str) -> list[str]:
    """The words of a commit message, with a star for what is a value."""
    plain = re.sub(r"\"[^\"]*\"|'[^']*'|`[^`]*`|\(?#\d+\)?|\bv?\d[\w.+-]*|[^\W_]+(?:[./_]+[^\W_]+)+", " * ", subject.lower())
    return re.sub(r"\*( \*)+", "*", " ".join(re.findall(r"[^\W\d]+|\*", plain))).split()


def _kinds(files: list[str]) -> set[str]:
    """Where files are and what they are, without their own names."""
    return {re.sub(r"[^/]+/(?=[^/]*$)", "*/", str(Path(f).parent.as_posix()) + "/") + Path(f).suffix + ("" if Path(f).suffix else Path(f).name) for f in files}


def alike(a: Commit, b: Commit) -> bool:
    """Whether two commits look like the same kind of job: nearly all words are the same but for the values, and so are the places. A fix is none."""
    x, y = _words(a.subject), _words(b.subject)
    if not a.files or not b.files or x[:1] != y[:1] or x[:1] in ([], ["merge"], ["revert"]) or x == ["*"] and set(a.files) != set(b.files) or {"fix", "fixes", "fixed", "typo", "typos"} & set(x):
        return False
    if difflib.SequenceMatcher(None, x, y, autojunk=False).ratio() < 0.72:
        return False
    here, there = _kinds(a.files), _kinds(b.files)
    return len(here & there) >= 0.6 * max(len(here), len(there))


@dataclass
class Change:
    """The commits of a job, with what was there before."""

    root: Path
    base: str
    tip: str
    before: str  # the branch
    branch: str  # afterwards
    earlier: str  # the subject of the commit that was like it


def change(work: Work) -> Change:
    """What came out of it in the project. Raises when it is not a job that came back."""
    root = top(work.cwd)
    if not root:
        raise ProjectJobError("not in a git project")
    all_, said = history(root), "\n".join([*work.commands(), *(r for _, _, r in work.steps)])
    made = [c for c in all_ if work.began - 2 <= c.at <= work.ended + 2 and (c.id[:7] in said or c.subject in said)]
    if not made:
        raise ProjectJobError("no commit of it is left in the project")
    made.sort(key=lambda c: c.at)
    for first, then in zip(made, made[1:]):
        if then.parents != [first.id]:
            raise ProjectJobError("its commits do not follow each other")
    if len(made[0].parents) != 1:
        raise ProjectJobError("a first commit or a merge is no such job")
    base, tip = made[0].parents[0], made[-1]
    mine = {c.id for c in made}
    before = next((c for c in all_ if c.id not in mine and c.at <= made[0].at and "[bot]" not in c.by and any(alike(c, m) for m in made)), None)
    if before is None:
        raise ProjectJobError(f"the first of its kind in this project: {tip.subject[:80]}")
    moves, goes = [], any(re.search(r"\bgit\b.*\b(checkout|switch)\b", c) for c in work.commands())  # you may have changed the branch just before
    for line in git(root, "log", "-g", "--format=%gs%x02%gd", "--date=unix", "HEAD", "-200", ok=True).splitlines():
        what, _, when = line.partition("\x02")
        m, t = re.match(r"checkout: moving from (\S+) to (\S+)$", what), re.search(r"@\{(\d+)\}", when)
        if goes and m and t and work.began - 2 <= float(t[1]) <= work.ended + 2:
            moves.insert(0, (m[1], m[2]))
    now = git(root, "branch", "--contains", tip.id, "--format=%(refname:short)", ok=True).split("\n")
    branch = moves[-1][1] if moves else (now[0].strip() or "main")
    return Change(root, base, tip.id, moves[0][0] if moves else branch, branch, before.subject)


# Trying a script on a copy -----------------------------------------------------------------------------------------


def copy(ch: Change, after: bool = False) -> Path:
    """The project as it was before the job, or as it was after it, in a folder of its own, with no way to a remote."""
    d = Path(tempfile.mkdtemp(prefix="nightskill-try-")) / ch.root.name
    git(ch.root, "clone", "-q", "--no-checkout", str(ch.root), str(d))
    for tag in [] if after else _tags(ch.root, ch.base, ch.tip):
        git(d, "tag", "-d", tag, ok=True)
    git(d, "checkout", "-q", "-B", ch.before, ch.tip if after else ch.base)
    git(d, "remote", "remove", "origin")
    for name in git(d, "for-each-ref", "--format=%(refname:short)", "refs/heads").split():
        if name != ch.before:
            git(d, "branch", "-qD", name)
    for key in ("user.name", "user.email"):
        git(d, "config", key, git(ch.root, "config", key, ok=True).strip() or "nightskill")
    for key in ("commit.gpgsign", "tag.gpgsign"):
        git(d, "config", key, "false")
    with (d / ".git" / "info" / "exclude").open("a", encoding="utf-8") as f:
        for name in git(ch.root, "ls-files", "-o", "-i", "--exclude-standard", "--directory", ok=True).splitlines():
            name = name.rstrip("/")
            if Path(name).name in PACKAGES and (d / name).parent.is_dir() and not (d / name).exists():
                with contextlib.suppress(OSError):
                    (d / name).symlink_to((ch.root / name).resolve(), target_is_directory=True)
                    f.write(f"/{name}\n")
    return d


def drop(d: Path) -> None:
    shutil.rmtree(d.parent, ignore_errors=True)


def _tags(root: Path, base: str, tip: str) -> list[str]:
    return git(root, "tag", "--merged", tip, "--no-merged", base, ok=True).split()


def _own_code(d: Path) -> list[str]:
    """After `pip install -e` the packages of a project name its own folder. In a copy, where they are a link, that is the folder of the original: these
    are the same places in the copy."""
    out = []
    for packages in (d / ".venv", d / "venv"):
        if not packages.is_symlink():
            continue
        root = packages.resolve().parent
        for site in (*packages.glob("lib/python*/site-packages"), packages / "Lib" / "site-packages"):
            lines = [x for f in site.glob("*.pth") for x in f.read_text(encoding="utf-8", errors="replace").splitlines()]
            for f in site.glob("__editable__*.py"):  # setuptools: {'package': '/the/folder/of/it'}
                lines += [str(Path(x).parent) for x in re.findall(r"'([^'\n]*[\\/][^'\n]*)'", f.read_text(encoding="utf-8", errors="replace"))]
            for line in lines:
                with contextlib.suppress(ValueError, OSError):
                    there = d / Path(line.strip()).resolve().relative_to(root) if Path(line.strip()).is_absolute() else None
                    if there and there.is_dir() and not there.resolve().is_relative_to(packages.resolve()):
                        out.append(str(there))
    return list(dict.fromkeys(out))


def _env(d: Path) -> dict[str, str]:
    """The environment of a run: as it is here, without keys, and never with a question on the screen."""
    secret = re.compile(r"(KEY|TOKEN|SECRET|PASSW|CREDENTIAL)", re.I)
    env = {k: v for k, v in os.environ.items() if not secret.search(k) and k not in ("PYTHONPATH", "VIRTUAL_ENV") and (not k.startswith(("GIT_", "NIGHTSKILL_")) or WHO.match(k))}
    own = [str(d / v / b) for v in (".venv", "venv") for b in ("bin", "Scripts") if (d / v / b).is_dir()]
    return env | {"PATH": os.pathsep.join([*own, env.get("PATH", "")]), "GIT_TERMINAL_PROMPT": "0", "GIT_EDITOR": "true", "PYTHONDONTWRITEBYTECODE": "1",
                  "PYTHONIOENCODING": "utf-8", "PYTHONUTF8": "1", **({"PYTHONPATH": os.pathsep.join(code)} if (code := _own_code(d)) else {})}


def _execute(script: str, d: Path, values: dict[str, str]) -> subprocess.CompletedProcess[str]:
    fd, name = tempfile.mkstemp(prefix="nightskill-", suffix=".py")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(script)
    try:
        return subprocess.run([sys.executable, "-E", "-B", "-X", "utf8", name, json.dumps(values)], cwd=d, env=_env(d), capture_output=True, text=True, encoding="utf-8",
                              errors="replace", stdin=subprocess.DEVNULL, timeout=RUN_S)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess([], 1, "", f"it was not done after {RUN_S:.0f} s")
    finally:
        os.unlink(name)


def _said(ran: subprocess.CompletedProcess[str]) -> str:
    """The end of both outputs: a test says on the first one what failed, and Python on the second one where."""
    return "\n".join(x for x in (ran.stdout.strip()[-900:], ran.stderr.strip()[-700:]) if x)


def _programs(commands: list[str]) -> set[str]:
    """The programs in the commands of the agent."""
    out = set()
    for part in re.split(r"&&|\|\||[;|\n(]", "\n".join(commands)):
        words = [w for w in part.split() if not re.match(r"^\w+=", w) and w not in ("timeout", "time", "then", "do", "if", "!") and not w.isdigit()]
        if words:
            out.add(re.split(r"[\\/]", words[0].strip("\"'"))[-1].removesuffix(".exe"))
    return out


def unsafe(script: str, commands: list[str]) -> str:
    """What the script does that a job in a project has no need for, or nothing. This guards against a slip, before it runs for the first time."""
    try:
        tree = ast.parse(script)
    except SyntaxError as exc:
        return f"it is no Python: {exc}"
    ran = _programs(commands) | {"git"}
    for node in ast.walk(tree):
        names = [a.name for a in node.names] if isinstance(node, ast.Import) else [node.module or ""] if isinstance(node, ast.ImportFrom) else []
        if other := [n for n in names if n.split(".")[0] not in (*MODULES, "__future__")]:
            return f"it imports {other[0]}: only {', '.join(MODULES)}"
        if isinstance(node, ast.ImportFrom) and node.module in ("os", "subprocess", "shutil"):
            return f"import {node.module} as a whole"
        if isinstance(node, ast.Attribute) and (node.attr.startswith("__") or node.attr == "rmtree" or isinstance(node.value, ast.Name) and node.value.id == "os"
                                                and (node.attr in OS_CALLS or node.attr.startswith(("exec", "spawn", "posix_spawn")))):
            return f"it uses {node.attr}"
        if isinstance(node, ast.Name) and node.id in ("eval", "exec", "compile", "__import__", "globals", "getattr", "setattr", "vars"):
            return f"it uses {node.id}"
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and re.match(r"^(~|/\w+/|[A-Za-z]:\\|(.*/)?\.\./)", node.value) and "\n" not in node.value:
            return f"it uses a path outside of the project: {node.value[:80]}"
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "subprocess":
            if node.attr not in ("run", "PIPE", "STDOUT", "DEVNULL", "CalledProcessError", "CompletedProcess", "TimeoutExpired"):
                return f"it uses subprocess.{node.attr}: only subprocess.run"
        if isinstance(node, ast.keyword) and node.arg == "shell":
            return "it uses a shell"
    return _unsafe_commands(tree, ran)


def _unsafe_commands(tree: ast.AST, ran: set[str]) -> str:
    """Every list that starts with a program is looked at, whether it is run at once or handed to a function first."""
    python = {p for p in ran if p.startswith("python")} | {"python", "python3"}
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr == "run" and isinstance(node.func.value, ast.Name)
                and node.func.value.id == "subprocess"):
            continue
        given = node.args[0] if node.args else None
        lists = [given] if isinstance(given, ast.List) else _lists(tree, given)
        if not lists:
            return "a command of it cannot be read: write subprocess.run([\"program\", ...]) with the program as a text"
        for one in lists:
            head, words = one.elts[0] if one.elts else None, [e.value for e in one.elts[1:] if isinstance(e, ast.Constant) and isinstance(e.value, str)]
            if isinstance(head, ast.Attribute) and head.attr == "executable":
                head = ast.Constant("python")
            if isinstance(head, ast.Starred):
                continue  # a list in front of it, which is looked at itself
            if not (isinstance(head, ast.Constant) and isinstance(head.value, str)):
                return "the program of a command is not written out as a text. To try something in a new environment is left out"
            name = re.split(r"[\\/]", head.value)[-1].removesuffix(".exe")
            if name in AWAY or name not in ran | python:
                return f"it runs {name}, which the agent did not run" if name not in AWAY else f"it runs {name}"
            if bad := next((w for w in words if AWAY_WORD.match(w)), ""):
                return f"it runs {name} {bad}: that is left to the agent"
            if name != "git" and any(INSTALLS.match(w) for w in words) and not any("lock" in w for w in words):
                return f"it installs something with {name}"
            if name.startswith("python") and "-c" in words:
                return "it runs Python code from a text"
    return ""


def _lists(tree: ast.AST, given: ast.AST | None) -> list[ast.List]:
    """The lists that can be meant by a name: what a function is called with, or what was put into it."""
    if isinstance(given, ast.BinOp):
        return [x for x in ast.walk(given) if isinstance(x, ast.List)][:1]
    name = given.id if isinstance(given, ast.Name) else ""
    if not name:
        return []
    out: list[ast.List] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Assign) and any(isinstance(t, ast.Name) and t.id == name for t in node.targets):
            if not isinstance(node.value, ast.List):
                return []
            out.append(node.value)
        if isinstance(node, (ast.For, ast.comprehension)) and isinstance(node.target, ast.Name) and node.target.id == name:
            if not isinstance(node.iter, (ast.List, ast.Tuple)) or not all(isinstance(e, ast.List) for e in node.iter.elts):
                return []
            out += node.iter.elts  # type: ignore[arg-type]
        if isinstance(node, ast.FunctionDef):
            args = [a.arg for a in node.args.args]
            star = node.args.vararg.arg if node.args.vararg else ""
            if name not in args and name != star:
                continue
            for call in ast.walk(tree):
                if not (isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == node.name):
                    continue
                if name == star:
                    out.append(ast.List(call.args[len(args):], ast.Load()))
                    continue
                at = args.index(name)
                one = call.args[at] if at < len(call.args) else next((k.value for k in call.keywords if k.arg == name), None)
                if not isinstance(one, ast.List):
                    return []
                out.append(one)
    return out


# Is it the same? ---------------------------------------------------------------------------------------------------


def swap(text: str, old: dict[str, str], new: dict[str, str]) -> str:
    """A text with the new values in the places of the old ones, also where they are written in another case."""
    pairs: dict[str, str] = {}
    for how in (str, str.capitalize, str.upper, str.lower, lambda v: v.replace("-", "_"), lambda v: v.replace("_", "-"),
                lambda v: re.sub(r"[\W_]+", "-", v.lower()).strip("-"), lambda v: re.sub(r"\W+", "_", v.lower()).strip("_")):
        for k, v in old.items():
            if how(v):
                pairs.setdefault(how(v), how(new[k]))
    if not pairs:
        return text
    return re.sub("|".join(re.escape(v) for v in sorted(pairs, key=len, reverse=True)), lambda m: pairs[m[0]], text)


def files(d: Path, base: str, tip: str) -> dict[str, str | None]:
    """The files that commits changed or made, with what is in them after that. None: deleted."""
    out: dict[str, str | None] = {}
    for line in git(d, "diff", "--name-status", "--no-renames", "-z", base, tip).split("\0\0"):
        parts = line.strip("\0").split("\0")
        for kind, name in zip(parts[::2], parts[1::2]):
            out[name] = None if kind == "D" else git(d, "show", f"{tip}:{name}")
    return out


def _near(d: Path, base: str, tip: str, name: str, beside: int = 2) -> set[int]:
    """The numbers of the lines that were written in a file, and of those beside them."""
    said = git(d, "diff", f"-U{beside}", "--no-color", "--no-ext-diff", "--no-renames", base, tip, "--", name)
    return {n for h in re.finditer(r"(?m)^@@ -\S+ \+(\d+)(?:,(\d+))? @@", said) for n in range(int(h[1]) - 1, int(h[1]) - 1 + int(h[2] or 1))}


def _still(line: str, hashes: bool) -> str:
    """A line without what is different each time. `hashes`: also without those, which follow from the other values."""
    return HASH.sub("#", NOW.sub("", line)) if hashes else NOW.sub("", line)


def _left(d: Path, base: str, tip: str, branch: str) -> dict[str, list[str]]:
    """What is there beside the files: the messages, the tags and the branch."""
    said = SIGNED.sub("", git(d, "log", "--format=%B", f"{base}..{tip}"))
    return {"commit message": [x.strip() for x in said.splitlines() if x.strip()], "tags": sorted(_tags(d, base, tip)), "branch": [branch]}


def differs(ch: Change, d: Path, old: dict[str, str], new: dict[str, str]) -> str:
    """Where the commit in the copy is not the one of the agent with the new values in it."""
    if left := git(d, "status", "--porcelain").strip():
        return f"not all of it was committed: {left[:300]}"
    want, got = files(ch.root, ch.base, ch.tip), files(d, ch.base, "HEAD")
    names = {swap(n, old, new): n for n in want}
    if set(names) != set(got):
        return f"it changed the files {sorted(got)}, and not {sorted(names)}"
    for n, was in names.items():
        a, b = want[was], got[n]
        if a is None or b is None:
            if a != b:
                return f"{n} is deleted in one and not in the other"
            continue
        x, should, y, must = a.split("\n"), swap(a, old, new).split("\n"), b.split("\n"), _near(ch.root, ch.base, ch.tip, was)
        if len(should) != len(y):
            lines = difflib.unified_diff(should, y, "as the agent does it", "as the script does it", lineterm="", n=0)
            return f"{n} is not the same:\n" + "\n".join(list(lines)[:30])
        for k, (one, two) in enumerate(zip(should, y)):
            if k and len(x) == len(y) and LINE.fullmatch(x[k]) and len(x[k]) == len(x[k - 1]) and two == x[k][0] * len(y[k - 1]):
                continue  # the line under a heading is as long as the heading
            by_chance = len(x) == len(y) and two == x[k] and k not in must  # a line far from the change may hold the old value
            if _still(two, old != new) != _still(one, old != new) and not by_chance:
                return f"{n}, line {k + 1}: the script wrote {two[:300]!r}, and with these inputs the agent's way gives {one[:300]!r}"
    a_, b_ = _left(ch.root, ch.base, ch.tip, ch.branch), _left(d, ch.base, "HEAD", git(d, "branch", "--show-current").strip())
    for what, is_ in b_.items():
        if (should := [swap(x, old, new) for x in a_[what]]) != is_:
            return f"the {what} is {is_}, and the agent's way gives {should}"
    return ""


def misses(ch: Change, d: Path, old: dict[str, str], new: dict[str, str]) -> str:
    """What is not there after the script ran once more, on top of the commit of the agent. That is how it is used from then on."""
    if left := git(d, "status", "--porcelain").strip():
        return f"not all of it was committed: {left[:300]}"
    got = files(d, ch.tip, "HEAD")
    for was, text in files(ch.root, ch.base, ch.tip).items():
        name = swap(was, old, new)
        if text is None:
            continue
        if name not in got:
            return f"it did not change {name}"
        near, lines, now = _near(ch.root, ch.base, ch.tip, was, 0), text.split("\n"), {_still(x, True) for x in (got[name] or "").split("\n")}
        for k in sorted(near):
            line = _still(swap(lines[k], old, new), True) if k < len(lines) else ""
            if line.strip() and not LINE.fullmatch(line) and line not in now:
                return f"{name} has no line {line[:300]!r}"
    return ""


class Input(BaseModel):
    name: str = Field(description="snake_case")
    description: str = Field(description="what to pass and in which form, with an example")
    value: str = Field(description="this time's value, exactly as in the request, or as the agent worded it")
    other: str = Field(description="another realistic value, clearly different")
    worded: bool = Field(False, description="not in the request: the agent worded it for this one, and it would be untrue of another")


class Computed(BaseModel):
    value: str = Field(description="what the agent wrote this time, to the letter: 0x010203 for the version 1.2.3")
    other: str = Field(description="what has to be there with the `other` values of the inputs")


class Written(BaseModel):
    again: bool = Field(description="the same kind of job can be done next time without thinking, with other values")
    name: str = Field("", description="a short command name with dashes: add-example")
    description: str = ""
    inputs: list[Input] = []
    computed: list[Computed] = Field([], description="numbers, codes and dates that the script computes from the inputs, in another form than theirs")
    between: str = Field("", description="what someone has to do in the project before this can be asked again, in a few words: open a new section 'Unreleased'. Empty for most jobs")
    script: str = ""

    @field_validator("script")
    @classmethod
    def _as_lines(cls, v: str) -> str:
        """A script that was escaped twice has no line break at all."""
        if "\n" not in v.strip() and "\\n" in v:
            with contextlib.suppress(ValueError):
                return str(json.loads(f'"{v.strip()}"'))
        return v


def wrong(w: Written, work: Work, ch: Change) -> str:
    """Why the script is not good enough, or nothing."""
    old, new = {i.name: i.value for i in w.inputs}, {i.name: i.other for i in w.inputs}
    if all(i.worded for i in w.inputs):
        return "it has no input. What the request names and what differs next time are inputs"
    bad = []  # all of it at once: each answer costs a try
    made = [v for v in files(ch.root, ch.base, ch.tip).values() if v] + [git(ch.root, "log", "--format=%B", f"{ch.base}..{ch.tip}")]
    for i in w.inputs:
        if i.worded and i.value and i.value.lower() not in work.asked.lower():
            if len(i.value) > WORDED:
                bad.append(f"the value of {i.name} is too long. When a job is mostly new text each time, `again` is false")
            elif not any(i.value in v for v in made):
                bad.append(f"the value of {i.name} is not in what the agent wrote, to the letter: {i.value!r}")
            if i.value == i.other or not i.other:
                bad.append(f"the other value of {i.name} has to differ from this time's")
        elif i.value.lower() not in work.asked.lower():
            bad.append(f"the value of {i.name} is not in the request: {i.value!r}. Only what the request names is an input")
        elif i.value == i.other or not i.other:
            bad.append(f"the other value of {i.name} has to differ from this time's")
        bad += [f"{i.name} cannot be {v!r}: an input may not start with a dash or hold .." for v in (i.value, i.other) if risky(v)]
        if len(i.value) > 3 and i.value in w.script:
            bad.append(f"the script has this time's value of {i.name} written in it: {i.value!r}. Build it from the input, also in comments and messages")
    for c in w.computed:
        if not c.value or c.value == c.other or len(c.value) > COMPUTED or not re.search(r"\d", c.value) or not any(c.value in v for v in made):
            bad.append(f"{c.value!r} is no computed value: that is a number, a code or a date of at most {COMPUTED} characters that the agent wrote, and another one with other inputs")
        elif c.value in w.script:
            bad.append(f"the script has the computed value {c.value!r} written in it. Compute it from the input")
    if why := unsafe(w.script, work.commands()):
        bad.append(f"this may not be in the script: {why}")
    if bad:
        return "\n".join(bad)
    for what, values in (("the same inputs", old), ("other inputs", new)):
        d = copy(ch)
        try:
            ran = _execute(w.script, d, values)
            said = json.dumps(values, ensure_ascii=False)
            if ran.returncode:
                return f"with {what} {said} it ended with {ran.returncode}: {_said(ran)}"
            forms = [{f"computed {n}": c.value for n, c in enumerate(w.computed)}, {f"computed {n}": c.other if values is new else c.value for n, c in enumerate(w.computed)}]
            if why := differs(ch, d, old | forms[0], values | forms[1]):
                place = (". If the values decide the place, choose `other` values that go to the same place. What the script computes from the inputs in another "
                         "form (a code, a date) belongs in `computed`") if values is new else ""
                return f"with {what} {said}: {why}{place}"
        finally:
            drop(d)
    d = copy(ch, after=True)
    try:
        ran = _execute(w.script, d, new)
        said = f"The next time it runs on top of this change. Tried there, with {json.dumps(new, ensure_ascii=False)},"
        if ran.returncode:
            return "" if w.between.strip() else f"{said} it ended with {ran.returncode}: {_said(ran)}"
        if why := misses(ch, d, old | forms[0], new | forms[1]):
            return f"{said} {why}"
    finally:
        drop(d)
    return ""


def shown_to_model(work: Work, ch: Change) -> str:
    diff = git(ch.root, "diff", "--no-color", "--no-ext-diff", "--no-renames", ch.base, ch.tip)
    if len(diff) > CHANGE:
        raise ProjectJobError("the change is too long for a job of this kind")
    out = [f"THE REQUEST\n{work.asked}\n\nTHE STEPS"]
    for n, (name, given, result) in enumerate(work.steps, 1):
        out.append(f"{n}. {name} {(given.get('command') or json.dumps(given, ensure_ascii=False))[:3000]}\n-> {result}")
    log = git(ch.root, "log", "--reverse", "--format=%B", f"{ch.base}..{ch.tip}")
    tags = ", ".join(_tags(ch.root, ch.base, ch.tip)) or "none"
    return "\n".join(out)[:SHOWN] + (f"\n\nWHAT CAME OUT OF IT\nThe branch was {ch.before}, then {ch.branch}. New tags: {tags}. Commit message:\n{log}\n"
                                     f"An earlier commit like it: {ch.earlier}\n\n{diff[:SHOWN]}")


async def learn(work: Work, reader: Any, tell: Callable[[str], None]) -> ProjectJob:
    """A script of what the agent did, kept only when it proves itself on copies of the project."""
    from nightskill.prompts import render

    ch = await asyncio.to_thread(change, work)
    tell(f"{ch.root.name}: this came back, like \"{ch.earlier[:80]}\": {work.asked[:100]}")
    system, text, note, why = render("watch_project", modules=", ".join(MODULES)), await asyncio.to_thread(shown_to_model, work, ch), "", ""
    for _ in range(TRIES):
        w = await reader(system, text + note, Written)
        if w is None:
            why = "the model gave no answer that can be used"
            continue
        if not w.again:
            raise ProjectJobError("it needs thought each time")
        why = await asyncio.to_thread(wrong, w, work, ch)
        if not why:
            name = re.sub(r"[^a-z0-9]+", "-", w.name.lower()).strip("-")[:48] or "project-job"
            needs = f" It stops when this has not been done before: {w.between.strip().rstrip('.')}." if w.between.strip() else ""
            return ProjectJob(name, w.description + needs, str(ch.root), {i.name: {"description": i.description, "example": i.value} for i in w.inputs}, w.script,
                              time.strftime("%Y-%m-%d"), ch.tip, sorted(files(ch.root, ch.base, ch.tip)))
        note = (f"\n\nYOUR LAST ANSWER\n{w.model_dump_json()}\n\nWHAT HAPPENED WHEN IT WAS TRIED ON A COPY OF THE PROJECT\n{why}\n\n"
                "Correct it and give the whole answer again.")
    raise ProjectJobError(f"no script of it did the same: {why[:400]}")


# Running it --------------------------------------------------------------------------------------------------------


def risky(v: str) -> bool:
    """A value that a command would take for an option, or a way out of the folder. A line of a list ("- Fixed it") is neither."""
    return bool(re.match(r"-(?! )", v)) or ".." in re.split(r"[\\/]", v)


def values_of(job: ProjectJob, given: dict[str, Any]) -> dict[str, str]:
    if missing := [n for n in job.inputs if not str(given.get(n, "")).strip()]:
        raise ProjectJobError(f"it needs {', '.join(f'{n} ({job.inputs[n]["description"]})' for n in missing)}")
    if unknown := [n for n in given if n not in job.inputs]:
        raise ProjectJobError(f"it has no input {unknown[0]}: {', '.join(job.inputs)}")
    values = {n: str(given[n]) for n in job.inputs}
    for n, v in values.items():
        if risky(v):
            raise ProjectJobError(f"{n} cannot be {v!r}")
    return values


def run(job: ProjectJob, given: dict[str, Any], folder: Path | None = None) -> str:
    """Does it in the project. When it fails, the project is put back as it was."""
    values, here = values_of(job, given), folder if folder and common(folder) == common(job.root) else Path(job.root)
    root = top(here)
    if not root:
        raise ProjectJobError(f"{job.root} is not a git project any more")
    if open_ := git(root, "status", "--porcelain").strip():
        raise ProjectJobError(f"there is work in the project that is not committed, and this job commits. Nothing was done. Commit it or put it aside first:\n{open_[:400]}")
    head, branch = git(root, "rev-parse", "HEAD").strip(), git(root, "branch", "--show-current").strip()
    refs = _refs(root)
    ran = _execute(job.script, root, values)
    if not ran.returncode and git(root, "rev-parse", "HEAD").strip() != head:
        return ran.stdout.strip()[-1500:]
    why = _said(ran) or "it made no commit"
    git(root, "reset", "-q", "--hard")
    git(root, "checkout", "-q", "-f", *([branch] if branch else ["--detach", head]))
    git(root, "reset", "-q", "--hard", head)
    for name in git(root, "ls-files", "-o", "--exclude-standard", "-z").split("\0"):  # there were none before
        if name:
            (root / name).unlink(missing_ok=True)
            with contextlib.suppress(OSError):
                (root / name).parent.rmdir()
    for ref in _refs(root) - refs:
        git(root, "update-ref", "-d", ref, ok=True)
    raise ProjectJobError(f"{why}\nThe project is as it was before")


def _refs(root: Path) -> set[str]:
    return set(git(root, "for-each-ref", "--format=%(refname)", "refs/heads", "refs/tags").split())
