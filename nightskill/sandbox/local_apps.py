"""What the Linux sandbox has installed, what apt offers, and installing on request.

Runs inside the desktop container, next to the slot daemon (standard library only). The app
finder (nightskill.agents.app_finder) reaches these functions through the daemon's /apps/*
endpoints. Nothing is installed unless the user confirmed it in the UI: the API calls
/apps/install only from POST /api/apps/accept.
"""

from __future__ import annotations

import configparser
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import time
import urllib.parse
from pathlib import Path
from typing import Any

PACKAGE_RE = re.compile(r"^[a-z0-9][a-z0-9+.-]{1,62}$")
DESKTOP_DIRS = ("/usr/share/applications", "/usr/local/share/applications", "~/.local/share/applications")
# Packages that are never a desktop app: libraries, headers, docs, data, language modules.
_NOT_APPS = re.compile(
    r"^(lib(?!re)|fonts-|python3?-|golang-|node-|r-cran-|ruby-|php-|perl-|texlive-|gir1\.2-|linux-)|"
    r"-(dev|dbg|dbgsym|doc|docs|data|common|l10n.*|help-.*|locale.*|plugins?|themes?|dbgsym)$"
)
_FIELD_CODES = re.compile(r"\s*%[fFuUdDnNickvm]")
DEB_DIR = Path(tempfile.gettempdir()) / "nightskill-debs"
# Process names that are a runtime, not the app: `pkill -x python3` would also kill the slot daemons.
INTERPRETERS = {"python", "python3", "bash", "sh", "dash", "java", "mono", "node", "perl", "ruby", "gjs", "env"}


class InstallError(RuntimeError):
    pass


# Installed apps -------------------------------------------------------------------


def clean_exec(exec_line: str) -> str:
    """Desktop entry Exec value -> a shell command: drops %U, %f and the other field codes."""
    return _FIELD_CODES.sub("", exec_line).replace("%%", "%").strip()


def parse_desktop_entry(text: str, desktop_id: str = "") -> dict[str, Any] | None:
    """A launchable GUI app from a .desktop file, or None (hidden entries, terminal tools, links)."""
    cp = configparser.ConfigParser(interpolation=None, strict=False)
    cp.optionxform = str  # keys are case sensitive
    try:
        cp.read_string(text)
    except configparser.Error:
        return None
    if "Desktop Entry" not in cp:
        return None
    e = cp["Desktop Entry"]
    if e.get("Type", "Application") != "Application" or not e.get("Exec") or not e.get("Name"):
        return None
    if any(e.get(k, "false").lower() == "true" for k in ("NoDisplay", "Hidden", "Terminal")):
        return None
    launch = clean_exec(e["Exec"])
    try:
        program = os.path.basename(shlex.split(launch)[0]) if launch else ""
    except ValueError:
        program = launch.split(" ", 1)[0]
    if program == "env":  # "env FOO=1 prog --x": the program is the first word without "="
        words = [w for w in shlex.split(launch)[1:] if "=" not in w]
        program = os.path.basename(words[0]) if words else ""
    return {
        "desktop_id": desktop_id,
        "name": e["Name"],
        "generic_name": e.get("GenericName", ""),
        "comment": e.get("Comment", ""),
        "launch": launch,
        "program": program,
        "categories": [c for c in e.get("Categories", "").split(";") if c],
        "keywords": [k for k in e.get("Keywords", "").split(";") if k],
        "wm_class": e.get("StartupWMClass", ""),
    }


def installed_apps() -> list[dict[str, Any]]:
    """Every GUI app with a desktop entry, by desktop id (a later directory wins, like the menus)."""
    found: dict[str, dict[str, Any]] = {}
    for d in DESKTOP_DIRS:
        base = Path(os.path.expanduser(d))
        if not base.is_dir():
            continue
        for f in sorted(base.rglob("*.desktop")):
            try:
                entry = parse_desktop_entry(f.read_text(errors="replace"), f.stem)
            except OSError:
                continue
            if entry is not None:
                found[f.stem] = entry
    return sorted(found.values(), key=lambda a: a["name"].lower())


# apt ----------------------------------------------------------------------------


def _run(cmd: list[str], timeout: float = 60) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def _sudo(args: list[str], timeout: float) -> subprocess.CompletedProcess[str]:
    if shutil.which("sudo") is None:
        raise InstallError("this sandbox cannot install apps (no sudo; the desktop image was built with ALLOW_APP_INSTALL=false)")
    res = _run(["sudo", "-n", *args], timeout=timeout)
    if res.returncode != 0 and "password is required" in res.stderr:
        raise InstallError("this sandbox cannot install apps (the desktop image was built with ALLOW_APP_INSTALL=false)")
    return res


def apt_ready(max_age_s: float = 24 * 3600) -> None:
    """Package lists exist and are recent: the image deletes them to stay small, so fetch them once."""
    lists = list(Path("/var/lib/apt/lists").glob("*_Packages"))
    if lists and time.time() - max(p.stat().st_mtime for p in lists) < max_age_s:
        return
    res = _sudo(["apt-get", "update", "-qq"], timeout=300)
    if res.returncode != 0:
        raise InstallError(f"apt-get update failed: {res.stderr.strip()[-300:]}")


def is_installed(package: str) -> bool:
    res = _run(["dpkg-query", "-W", "-f=${Status}", package], timeout=10)
    return res.returncode == 0 and "install ok installed" in res.stdout


def apt_search(terms: list[str], names: list[str], limit: int = 40) -> list[dict[str, Any]]:
    """Desktop-app packages for free-text terms ("spreadsheet") and exact names ("gnumeric")."""
    apt_ready()
    out: dict[str, dict[str, Any]] = {}
    for name in names[:6]:
        name = name.strip().lower()
        if not PACKAGE_RE.match(name):
            continue
        res = _run(["apt-cache", "show", "--no-all-versions", name], timeout=30)
        if res.returncode == 0:
            m = re.search(r"^Description(?:-en)?: (.+)$", res.stdout, re.M)
            out[name] = {"package": name, "summary": m.group(1) if m else "", "exact": True}
    for term in terms[:4]:
        words = [w for w in re.split(r"\s+", term.strip().lower()) if w][:3]
        if not words:
            continue
        res = _run(["apt-cache", "search", "--", *[re.escape(w) for w in words]], timeout=30)
        hits = 0
        for line in res.stdout.splitlines():
            pkg, _, summary = line.partition(" - ")
            if not PACKAGE_RE.match(pkg) or _NOT_APPS.search(pkg) or pkg in out:
                continue
            out[pkg] = {"package": pkg, "summary": summary.strip(), "exact": False}
            hits += 1
            if hits >= 25:
                break
    items = list(out.values())[:limit]
    for it in items:
        it["installed"] = is_installed(it["package"])
    return items


def _install(target: str, timeout: float) -> list[dict[str, Any]]:
    before = {a["desktop_id"] for a in installed_apps()}
    res = _sudo(["apt-get", "install", "-y", "--no-install-recommends", target], timeout=timeout)
    if res.returncode != 0:
        tail = (res.stderr.strip() or res.stdout.strip())[-400:]
        raise InstallError(f"apt-get install {os.path.basename(target)} failed: {tail}")
    return [a for a in installed_apps() if a["desktop_id"] not in before]


def apt_install(package: str, timeout: float = 900) -> dict[str, Any]:
    """Installs one package. Returns the desktop apps it added (all apps when it was already there)."""
    if not PACKAGE_RE.match(package or ""):
        raise InstallError(f"not a valid package name: {package!r}")
    apt_ready()
    already = is_installed(package)
    new = _install(package, timeout)
    return {"package": package, "already_installed": already, "new_apps": new}


def deb_install(url: str, timeout: float = 900) -> dict[str, Any]:
    """Downloads a .deb from an http(s) link the user gave and installs it with its dependencies."""
    parts = urllib.parse.urlparse(url)
    if parts.scheme not in ("http", "https"):
        raise InstallError("only http and https links can be installed")
    name = re.sub(r"[^A-Za-z0-9._+-]", "_", os.path.basename(parts.path) or "package.deb")
    if not name.endswith(".deb"):
        name += ".deb"
    DEB_DIR.mkdir(parents=True, exist_ok=True)
    path = DEB_DIR / name
    res = _run(["curl", "-fsSL", "--max-filesize", str(800 * 1024 * 1024), "-o", str(path), url], timeout=600)
    if res.returncode != 0:
        raise InstallError(f"could not download {url}: {res.stderr.strip()[-200:]}")
    apt_ready()
    new = _install(str(path), timeout)
    return {"package": name, "already_installed": False, "new_apps": new}


# Probe --------------------------------------------------------------------------


def _xdotool(*args: str) -> str:
    res = _run(["xdotool", *args], timeout=10)
    return res.stdout.strip() if res.returncode == 0 else ""


def _windows() -> set[str]:
    return set(_xdotool("search", "--onlyvisible", "--name", ".").split())


def _atspi_apps() -> dict[int, str]:
    try:
        import pyatspi
    except ImportError:
        return {}
    out: dict[int, str] = {}
    desktop = pyatspi.Registry.getDesktop(0)
    for i in range(desktop.childCount):
        try:
            a = desktop.getChildAtIndex(i)
            if a is not None and a.name:
                out[a.get_process_id()] = a.name
        except Exception:  # noqa: BLE001
            continue
    return out


def probe(launch: str, timeout: float = 60) -> dict[str, Any]:
    """Starts an app once and reads what the driver needs to find it: process, window class, a11y name.

    The app is closed again before returning. Fields it could not read are empty: the caller
    falls back to the program name.
    """
    env = {**os.environ, "GTK_MODULES": "gail:atk-bridge", "NO_AT_BRIDGE": "0", "GTK_A11Y": "atspi"}
    before_windows, before_a11y = _windows(), _atspi_apps()
    started = time.time()
    proc = subprocess.Popen(["bash", "-lc", launch], env=env, cwd=os.environ.get("HOME", "/tmp"),
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    info: dict[str, Any] = {"ok": False, "process": "", "wm_class": "", "atspi_name": "", "window_title": "",
                            "startup_s": 0.0}
    try:
        while time.time() - started < timeout:
            new = sorted(_windows() - before_windows)
            if new:
                time.sleep(1.5)  # let the accessibility bus register the app
                wid = new[-1]
                info["window_title"] = _xdotool("getwindowname", wid)
                cls = _run(["xprop", "-id", wid, "WM_CLASS"], timeout=5).stdout
                names = re.findall(r'"([^"]*)"', cls)
                info["wm_class"] = names[-1] if names else ""
                pid = _xdotool("getwindowpid", wid)
                info["_pid"] = pid if pid.isdigit() else ""
                if pid.isdigit():
                    try:
                        info["process"] = Path(f"/proc/{pid}/comm").read_text().strip()
                    except OSError:
                        pass
                a11y = _atspi_apps()
                if pid.isdigit() and int(pid) in a11y:
                    info["atspi_name"] = a11y[int(pid)]
                else:
                    added = [n for p, n in a11y.items() if p not in before_a11y]
                    info["atspi_name"] = added[-1] if added else ""
                info["ok"] = True
                info["startup_s"] = round(time.time() - started, 1)
                break
            if proc.poll() not in (None, 0):
                info["error"] = f"`{launch}` exited with code {proc.returncode}"
                break
            time.sleep(0.4)
        else:
            info["error"] = f"no window appeared within {timeout:.0f}s"
    finally:
        pid = info.pop("_pid", "")
        if pid:  # the window's own process only, never by name
            try:
                os.kill(int(pid), 15)
            except (ProcessLookupError, ValueError):
                pass
        if info.get("process") in INTERPRETERS:
            info["process"] = ""
        try:
            os.killpg(proc.pid, 15)
        except ProcessLookupError:
            pass
    return info
