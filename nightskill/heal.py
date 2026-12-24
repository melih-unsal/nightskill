"""Self-healing: check that the learned tools still work on the app, relearn the ones that broke, on a schedule.

    nightskill heal todo --check-only     run the tools' tests and write health.json
    nightskill heal todo --lite           relearn and retest the broken tools without Docker
    nightskill schedule todo --at 03:00   every night, from cron (Linux, macOS) or the Task Scheduler (Windows)
    nightskill diff todo                  what changed in the tools since the last version

A tool is broken when its generated test fails now, or when it failed for an agent (failures.jsonl, written by
the runtime). `heal` repairs both, through the same run as `nightskill repair`.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

HISTORY = "history"
KEEP = 20  # earlier versions of tool_specs.json kept per app


# health -------------------------------------------------------------------------------------------------------


def tool_of(test: str, tools: list[str]) -> str | None:
    """The tool a generated test checks: test_todo_add_1 checks todo_add."""
    name = re.sub(r"_\d+$", "", test.removeprefix("test_"))
    return name if name in tools else next((t for t in sorted(tools, key=len, reverse=True)
                                            if test.removeprefix("test_").startswith(t + "_")), None)


def summarize(results: dict[str, dict[str, Any]], tools: list[str]) -> dict[str, Any]:
    """{ok, working, failing: {tool: why}, tests, error} from the results of the generated tests."""
    failing: dict[str, str] = {}
    working: set[str] = set()
    blocked: set[str] = set()
    error = ""
    for test, r in results.items():
        if test.startswith("__"):  # the tests did not run at all (a timeout, an import error)
            error = r.get("message", "")
            continue
        tool = tool_of(test, tools)
        if tool is None:
            continue
        if r.get("passed"):
            working.add(tool)
            continue
        why = (r.get("message") or "its test failed").strip().splitlines()[0][:300]
        # A test that first calls another tool to set things up (a task to mark done) fails with that tool: the
        # other tool is broken, this one is only not tested.
        m = re.search(r"Error calling tool '(\w+)'", why)
        why = re.sub(r"^[\w.]*Error: Error calling tool '\w+': ", "", why)
        if m and m.group(1) != tool and m.group(1) in tools:
            failing.setdefault(m.group(1), why)
            blocked.add(tool)
        else:
            failing.setdefault(tool, why)
    working -= set(failing)
    blocked -= set(failing) | working
    return {"ok": not failing and not error and bool(working), "working": sorted(working), "failing": failing,
            "untested": sorted(set(tools) - working - set(failing)), "blocked": sorted(blocked), "tests": len(results),
            "error": error[:1500]}


def check(server_dir: Path, sandbox_url: str) -> dict[str, Any]:
    """Runs the generated tests of an app and writes health.json next to its server."""
    import asyncio

    from nightskill.generation.testing import run_pytest

    tools = list(json.loads((server_dir / "tool_specs.json").read_text()))
    started = time.monotonic()
    results = asyncio.run(run_pytest(server_dir, sandbox_url))
    health = {"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "app": server_dir.parent.name,
              **summarize(results, tools), "seconds": round(time.monotonic() - started, 1)}
    (server_dir / "health.json").write_text(json.dumps(health, indent=2) + "\n")
    if health["ok"]:
        note_verified(server_dir.parent, health["at"][:10], len(health["working"]), len(tools))
    return health


def note_verified(app_dir: Path, day: str, working: int, tools: int) -> None:
    """Writes into the app's report.md when its tools last passed their tests on the app: the hub shows that day."""
    report = app_dir / "report.md"
    if not report.exists():
        return
    lines = [ln for ln in report.read_text().split("\n") if not ln.startswith("- Last verified: ")]
    after = next((n for n, ln in enumerate(lines) if ln.startswith("- Generated: ")), 0)
    lines.insert(after + 1, f"- Last verified: {day} ({working} of {tools} tools passed their tests)  ")
    report.write_text("\n".join(lines))


def last_health(server_dir: Path) -> dict[str, Any] | None:
    try:
        return json.loads((server_dir / "health.json").read_text())
    except (OSError, ValueError):
        return None


def mark_repaired(server_dir: Path, tools: list[str]) -> None:
    """After a repair verified these tools on the app, health.json says they work."""
    health = last_health(server_dir)
    if not health or not tools:
        return
    for t in tools:
        health["failing"].pop(t, None)
        if t not in health["working"]:
            health["working"].append(t)
    health["working"].sort()
    health["repaired"] = sorted(set(health.get("repaired") or []) | set(tools))
    health["ok"] = not health["failing"] and not health.get("error")
    (server_dir / "health.json").write_text(json.dumps(health, indent=2) + "\n")


# history and diff ---------------------------------------------------------------------------------------------


def snapshot(server_dir: Path, new_text: str) -> Path | None:
    """Keeps the current tool_specs.json in history/ before it is replaced by a different one."""
    current = server_dir / "tool_specs.json"
    if not current.exists():
        return None
    old = current.read_text()
    try:
        if json.loads(old) == json.loads(new_text):
            return None
    except ValueError:
        pass
    hist = server_dir / HISTORY
    hist.mkdir(exist_ok=True)
    path = hist / f"tool_specs-{time.strftime('%Y%m%d-%H%M%S')}.json"
    n = 1
    while path.exists():
        n += 1
        path = hist / f"tool_specs-{time.strftime('%Y%m%d-%H%M%S')}-{n}.json"
    path.write_text(old)
    for stale in versions(server_dir)[:-KEEP]:
        stale.unlink()
    return path


def versions(server_dir: Path) -> list[Path]:
    """Earlier versions of the tools, oldest first."""
    hist = server_dir / HISTORY
    return sorted(hist.glob("tool_specs-*.json"), key=lambda p: p.stat().st_mtime_ns) if hist.is_dir() else []


def _steps(spec: dict[str, Any]) -> list[str]:
    out = []
    for st in spec.get("steps") or []:
        target = " ".join(str(st.get(k)) for k in ("role", "name", "text", "keys", "source") if st.get(k))
        out.append(f"{st.get('op')} {target}".strip())
    return out


def diff(old: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """{added, removed, changed: {tool: [what changed]}} between two versions of tool_specs.json."""
    changed: dict[str, list[str]] = {}
    for name in sorted(set(old) & set(new)):
        a, b = old[name], new[name]
        what = []
        if (a.get("description") or "").strip() != (b.get("description") or "").strip():
            what.append("description")
        pa = [(p["name"], p.get("type")) for p in a.get("params") or []]
        pb = [(p["name"], p.get("type")) for p in b.get("params") or []]
        if pa != pb:
            what.append(f"arguments: {', '.join(n for n, _ in pa) or 'none'} -> {', '.join(n for n, _ in pb) or 'none'}")
        sa, sb = _steps(a), _steps(b)
        if sa != sb:
            gone = [s for s in sa if s not in sb]
            new_ = [s for s in sb if s not in sa]
            what.append("steps" + (f": - {'; '.join(gone[:3])}" if gone else "") + (f" + {'; '.join(new_[:3])}" if new_ else ""))
        if bool(a.get("destructive")) != bool(b.get("destructive")):
            what.append("now destructive" if b.get("destructive") else "no longer destructive")
        if what:
            changed[name] = what
    return {"added": sorted(set(new) - set(old)), "removed": sorted(set(old) - set(new)), "changed": changed}


# schedule ------------------------------------------------------------------------------------------------------

MARK = "# nightskill heal"


def heal_command(app: str, lite: bool, budget: float, notify: str | None = None) -> list[str]:
    exe = shutil.which("nightskill") or f"{sys.executable} -m nightskill.cli"
    head = shlex.split(exe) if " " in exe else [exe]
    return [*head, "heal", app, *(["--lite"] if lite else []), "--budget", f"{budget:g}", "--no-browser",
            *(["--notify", notify] if notify else [])]


def cron_line(app: str, hour: int, minute: int, lite: bool, budget: float, cwd: Path, log: Path,
              notify: str | None = None) -> str:
    cmd = " ".join(shlex.quote(c) for c in heal_command(app, lite, budget, notify))
    return (f"{minute} {hour} * * * cd {shlex.quote(str(cwd))} && NIGHTSKILL_NO_BROWSER=1 {cmd} "
            f">> {shlex.quote(str(log))} 2>&1 {MARK} {app}")


def schtasks_args(app: str, hour: int, minute: int, lite: bool, budget: float, cwd: Path, log: Path,
                  notify: str | None = None) -> list[str]:
    cmd = subprocess.list2cmdline(heal_command(app, lite, budget, notify))
    return ["schtasks", "/Create", "/F", "/SC", "DAILY", "/TN", f"nightskill-heal-{app}", "/ST", f"{hour:02d}:{minute:02d}",
            "/TR", f'cmd /c "cd /d {cwd} && set NIGHTSKILL_NO_BROWSER=1 && {cmd} >> {log} 2>&1"']


def parse_time(at: str) -> tuple[int, int]:
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", at.strip())
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        raise ValueError(f"{at!r} is not a time of day: use HH:MM, for example 03:00")
    return int(m.group(1)), int(m.group(2))


def _crontab() -> str:
    r = subprocess.run(["crontab", "-l"], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else ""


def _write_crontab(text: str) -> None:
    subprocess.run(["crontab", "-"], input=text, text=True, check=True)


def without(crontab: str, app: str) -> str:
    keep = [ln for ln in crontab.splitlines() if not ln.rstrip().endswith(f"{MARK} {app}")]
    return "\n".join(keep) + ("\n" if keep else "")


def install_schedule(app: str, line_or_args: str | list[str]) -> str:
    """Adds (or replaces) the nightly heal of `app`. Returns where it went."""
    if isinstance(line_or_args, list):
        subprocess.run(line_or_args, check=True, capture_output=True, text=True)
        return f"the Task Scheduler (nightskill-heal-{app})"
    _write_crontab(without(_crontab(), app) + line_or_args + "\n")
    return "your crontab"


def remove_schedule(app: str) -> bool:
    if os.name == "nt":
        r = subprocess.run(["schtasks", "/Delete", "/F", "/TN", f"nightskill-heal-{app}"], capture_output=True)
        return r.returncode == 0
    current = _crontab()
    if f"{MARK} {app}" not in current:
        return False
    _write_crontab(without(current, app))
    return True


def scheduled(app: str) -> str | None:
    """The installed schedule line of `app`, if any (cron only)."""
    if os.name == "nt" or not shutil.which("crontab"):
        return None
    return next((ln for ln in _crontab().splitlines() if ln.rstrip().endswith(f"{MARK} {app}")), None)


# self-repair: the tools that broke in use (ns_runtime.note_failure) -----------------------------------------------

RECENT_DAYS = 7


def self_repair_dirs() -> list[Path]:
    """The folders the generated servers note their failures in (ns_runtime.repair_dirs): nightskill's data folder,
    which it gives the servers it registers, and the home folder's, for a server that was given none."""
    from nightskill.config import get_settings

    out: list[Path] = []
    for d in (Path(get_settings().data_dir) / "self-repair", Path.home() / ".nightskill" / "self-repair"):
        if d.resolve() not in [o.resolve() for o in out]:
            out.append(d)
    return out


def _rows(path: Path) -> list[dict[str, Any]]:
    try:
        lines = path.read_text(errors="replace").splitlines()
    except OSError:
        return []
    out = []
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("tool"):
            out.append(row)
    return out


def recent_failures(app: str | None = None, days: float = RECENT_DAYS, now: float | None = None) -> list[dict[str, Any]]:
    """One entry per tool that failed in use in the last `days` days, the latest first: {app, tool, count, at, error,
    version, repairs} (repairs: how many nightskill started by itself in the last day)."""
    now = time.time() if now is None else now
    found: dict[tuple[str, str], dict[str, Any]] = {}
    repairs: dict[tuple[str, str], int] = {}
    for d in self_repair_dirs():
        for r in _rows(d / "failures.jsonl"):
            key = (str(r.get("app") or ""), str(r["tool"]))
            if (app and key[0] != app) or now - float(r.get("ts") or 0) > days * 86400:
                continue
            seen = found.setdefault(key, {"app": key[0], "tool": key[1], "count": 0, "ts": 0.0})
            seen["count"] += 1
            if float(r.get("ts") or 0) >= seen["ts"]:
                seen.update(ts=float(r.get("ts") or 0), at=r.get("at", ""), error=r.get("error", ""),
                            version=r.get("version", ""))
        for r in _rows(d / "repairs.jsonl"):
            key = (str(r.get("app") or ""), str(r["tool"]))
            if now - float(r.get("ts") or 0) < 86400:
                repairs[key] = repairs.get(key, 0) + 1
    for key, f in found.items():
        f["repairs"] = repairs.get(key, 0)
    return sorted(found.values(), key=lambda f: -f["ts"])


def forget_noted(app: str, tools: list[str]) -> None:
    """Repaired tools start counting their failures again from none."""
    if not tools:
        return
    for d in self_repair_dirs():
        path = d / "failures.jsonl"
        if not path.exists():
            continue
        rows = _rows(path)
        keep = [r for r in rows if not (r.get("app") == app and r.get("tool") in tools)]
        if len(keep) != len(rows):
            path.write_text("".join(json.dumps(r) + "\n" for r in keep))


def auto_repair_settings() -> dict[str, Any]:
    """The self-repair setting as the servers read it (ns_runtime.repair_settings), and where it is saved."""
    out: dict[str, Any] = {"auto": False, "per_day": 2, "budget": 0.3, "lite": True}
    for d in self_repair_dirs():
        try:
            saved = json.loads((d / "settings.json").read_text())
        except (OSError, ValueError):
            continue
        if isinstance(saved, dict):
            out.update({k: saved[k] for k in out if k in saved})
            break
    env = os.environ.get("NIGHTSKILL_AUTO_REPAIR", "").strip().lower()
    if env:
        out["auto"], out["from_env"] = env not in ("0", "false", "no", "off"), True
    if os.environ.get("NIGHTSKILL_AUTO_REPAIR_PER_DAY", "").strip().isdigit():
        out["per_day"] = int(os.environ["NIGHTSKILL_AUTO_REPAIR_PER_DAY"])
    return out


def set_auto_repair(on: bool, per_day: int | None = None, budget: float | None = None) -> Path:
    """Saves the self-repair setting in nightskill's data folder, where the servers it registered read it."""
    path = self_repair_dirs()[0] / "settings.json"
    try:
        saved = json.loads(path.read_text())
    except (OSError, ValueError):
        saved = {}
    saved = saved if isinstance(saved, dict) else {}
    saved["auto"] = on
    if per_day is not None:
        saved["per_day"] = max(0, per_day)
    if budget is not None:
        saved["budget"] = budget
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(saved, indent=2) + "\n")
    return path
