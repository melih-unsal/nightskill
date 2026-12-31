"""A private desktop on this Linux machine: what one Docker sandbox slot is, without Docker.

    nightskill learn calculator --lite          a desktop app, learned on a private desktop
    nightskill daemon --private --port 7001     serve one for the learned tools

The agents never touch your screen, your mouse or your keyboard. The app runs on its own X display (Xvfb, which
works under Wayland too), with its own HOME, D-Bus session and accessibility (AT-SPI) bus, so it starts like a
new install: your own settings and documents are not used, and closing it never closes the copy you have open.

Needs, once: sudo apt install xvfb dbus-x11 at-spi2-core xdotool python3-gi python3-pyatspi libatk-adaptor
"""

from __future__ import annotations

import contextlib
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import tomllib
from pathlib import Path

APT = "sudo apt install xvfb dbus-x11 at-spi2-core xdotool python3-gi python3-pyatspi libatk-adaptor"
PROGRAMS = {"Xvfb": "xvfb", "dbus-launch": "dbus-x11", "xdotool": "xdotool"}
BUS_LAUNCHERS = ("/usr/libexec/at-spi-bus-launcher", "/usr/lib/at-spi2-core/at-spi-bus-launcher",
                 "/usr/lib/at-spi-bus-launcher", "/usr/lib64/at-spi-bus-launcher")
SCREEN = "1280x800"
DISPLAYS = "/tmp"  # noqa: S108 - where X keeps the numbers in use, whatever TMPDIR says: they are of the whole machine
# What GTK, Qt, LibreOffice and Electron need to report their windows to the accessibility bus.
A11Y_ENV = {
    "NO_AT_BRIDGE": "0", "GTK_MODULES": "gail:atk-bridge", "QT_ACCESSIBILITY": "1",
    "QT_LINUX_ACCESSIBILITY_ALWAYS_ON": "1", "ACCESSIBILITY_ENABLED": "1", "GNOME_ACCESSIBILITY": "1",
    "GTK_A11Y": "atspi", "SAL_USE_VCLPLUGIN": "gtk3",
}


def bus_launcher() -> str | None:
    return next((p for p in BUS_LAUNCHERS if os.path.exists(p)), None)


def pyatspi_ok(python: str | None = None) -> bool:
    """Whether the daemon's Python can read the accessibility tree (with the system's PyGObject when it has to)."""
    code = "from nightskill.drivers.system_gi import ensure_pyatspi; ensure_pyatspi()"
    try:
        r = subprocess.run([python or sys.executable, "-c", code], capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return False
    return r.returncode == 0


def problems() -> list[str]:
    """What this machine lacks to run a private desktop, as package names; [] when it has everything."""
    if not sys.platform.startswith("linux"):
        return []
    missing = [pkg for prog, pkg in PROGRAMS.items() if shutil.which(prog) is None]
    if bus_launcher() is None:
        missing.append("at-spi2-core")
    if not pyatspi_ok():
        missing.append("python3-pyatspi")
    return missing


def reinstall_with(python: str) -> str:
    """The command that installs nightskill again with another Python, the way it was installed."""
    home, extras = Path(sys.prefix), "lite"
    if (receipt := home / "uv-receipt.toml").is_file():
        with contextlib.suppress(OSError, ValueError, LookupError):
            wants = tomllib.loads(receipt.read_text())["tool"]["requirements"]
            extras = ",".join(next(r for r in wants if r["name"] == "nightskill").get("extras") or [extras])
        return f'uv tool install --reinstall --python {python} "nightskill[{extras}]"'
    if (home / "pipx_metadata.json").is_file():
        return f"pipx reinstall --python {python} nightskill"
    return f"{python} -m venv nightskill-venv && nightskill-venv/bin/pip install \"nightskill[{extras}]\""


def fix_for(missing: list[str]) -> str:
    extra = ""
    if "python3-pyatspi" in missing:
        from nightskill.drivers.system_gi import system_python

        # The packages are there, for the system's Python, and nightskill runs on another one: apt has nothing to add.
        if (found := system_python()) and found[0] >= 12:
            what = [m for m in missing if m != "python3-pyatspi"]
            return ((f"install them once: {APT}. Then " if what else "") + "nightskill has to run on the system's Python, "
                    f"3.{found[0]}, which this Linux made its accessibility packages for: {reinstall_with(found[1])}")
        extra = (" PyGObject comes from the system: nightskill finds it when this Python has the system's version"
                 f" (python3 --version), so for Python {sys.version_info.major}.{sys.version_info.minor} use that"
                 " version, or `pip install PyGObject pyatspi` in this environment.")
    return f"install them once: {APT}.{extra}"


def free_display(start: int = 70) -> int:
    for n in range(start, start + 200):
        if not os.path.exists(f"{DISPLAYS}/.X11-unix/X{n}") and not os.path.exists(f"{DISPLAYS}/.X{n}-lock"):
            return n
    raise RuntimeError("no free X display number between :70 and :270")


PR_SET_PDEATHSIG = 1


def die_with_parent() -> None:
    """In a child before it runs: Linux sends it SIGTERM when nightskill exits, however it exits (kill -9 too), so
    a stopped run or daemon never leaves its private desktop behind."""
    try:
        import ctypes

        ctypes.CDLL(None, use_errno=True).prctl(PR_SET_PDEATHSIG, signal.SIGTERM)
    except Exception:  # noqa: BLE001 - not Linux, or no prctl: stop() still cleans up
        pass


def file_chooser_in_home(home: Path) -> None:
    """GTK's Save and Export dialogs open on "Recently Used", which on a fresh desktop holds no folder: GIMP's
    Export then says "Please select a folder below" and a typed file name saves nothing. They open in the app's
    working folder (this home) instead, as on a desktop someone has used.

    They also always show the box a path is typed into. A fresh GTK shows a row of folder buttons instead, until
    someone clicks the pencil button once and GTK remembers it: a tool learned on the desktop where that happened
    typed its path into the box, and on the next fresh desktop found no box to type into."""
    ini = home / ".config" / "gtk-2.0" / "gtkfilechooser.ini"
    if not ini.exists():
        ini.parent.mkdir(parents=True, exist_ok=True)
        ini.write_text("[Filechooser Settings]\nStartupMode=cwd\nLocationMode=filename-entry\n")
        return
    lines = [ln for ln in ini.read_text().splitlines() if not ln.startswith("LocationMode=")]
    at = next((i + 1 for i, ln in enumerate(lines) if ln.strip() == "[Filechooser Settings]"), None)
    if at is None:
        lines, at = ["[Filechooser Settings]", *lines], 1
    lines.insert(at, "LocationMode=filename-entry")
    ini.write_text("\n".join(lines) + "\n")


class PrivateDesktop:
    """Start with .start(home), use .env for the processes that should run on it, .stop() at the end."""

    def __init__(self, screen: str = SCREEN, visible: bool = False, own_home: bool = False, title: str = "") -> None:
        # visible: a window on this screen (Xephyr) instead of an unseen display (Xvfb). own_home: the apps run
        # with your HOME and settings, so they are the copies you are signed in to (learn --account).
        self.screen = screen
        self.visible = visible
        self.own_home = own_home
        self.title = title or "nightskill"
        self.display = ""
        self.env: dict[str, str] = {}
        self._procs: list[subprocess.Popen] = []
        self._dbus_pid: int | None = None

    def _claim_display(self) -> int:
        """A free display number no other desktop takes in the same moment: two started together both saw :71 free,
        and their apps shared one screen. The number is held by a lock file until this process ends."""
        import fcntl

        start = 70
        while True:
            n = free_display(start)
            try:
                lock = open(f"{DISPLAYS}/.nightskill-X{n}.lock", "w")  # noqa: SIM115 - held while it runs
            except PermissionError:  # another user's
                start = n + 1
                continue
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                lock.close()
                start = n + 1
                continue
            self._lock = lock
            return n

    def start(self, home: Path, log_dir: Path | None = None) -> dict[str, str]:
        home = Path(home)
        log_dir = Path(log_dir or home)
        log_dir.mkdir(parents=True, exist_ok=True)
        if not self.own_home:  # your own HOME is left as it is: no folders made, no settings changed
            (home / ".config").mkdir(parents=True, exist_ok=True)
            (home / "Documents").mkdir(parents=True, exist_ok=True)
            file_chooser_in_home(home)
        n = self._claim_display()
        self.display = f":{n}"
        if self.visible:
            self._spawn(["Xephyr", self.display, "-screen", self.screen, "-title", self.title, "-nolisten", "tcp",
                         "-ac", "-resizeable", "+extension", "RANDR"], log_dir / "xephyr.log", os.environ.copy())
        else:
            self._spawn(["Xvfb", self.display, "-screen", "0", f"{self.screen}x24", "-nolisten", "tcp", "-ac",
                         "+extension", "RANDR"], log_dir / "xvfb.log", os.environ.copy())
        for _ in range(100):
            if os.path.exists(f"{DISPLAYS}/.X11-unix/X{n}"):
                break
            time.sleep(0.1)
        else:
            self.stop()
            raise RuntimeError(f"the private display {self.display} did not start, see {log_dir / ('xephyr.log' if self.visible else 'xvfb.log')}")
        runtime = (log_dir if self.own_home else home) / ".runtime"
        runtime.mkdir(mode=0o700, exist_ok=True)
        env = {k: v for k, v in os.environ.items() if k not in ("DBUS_SESSION_BUS_ADDRESS", "WAYLAND_DISPLAY",
                                                                 "AT_SPI_BUS_ADDRESS", "XDG_SESSION_TYPE")}
        env.update(DISPLAY=self.display, XDG_RUNTIME_DIR=str(runtime), XDG_SESSION_TYPE="x11", **A11Y_ENV)
        if not self.own_home:
            env.update(HOME=str(home), XDG_CONFIG_HOME=str(home / ".config"), NIGHTSKILL_OWN_HOME=str(home))
        out = subprocess.run(["dbus-launch", "--sh-syntax", "--exit-with-x11"], env=env, capture_output=True, text=True, timeout=20).stdout
        addr = re.search(r"DBUS_SESSION_BUS_ADDRESS='([^']+)'", out)
        pid = re.search(r"DBUS_SESSION_BUS_PID=(\d+)", out)
        if not addr:
            self.stop()
            raise RuntimeError("dbus-launch did not start a session bus for the private desktop")
        env["DBUS_SESSION_BUS_ADDRESS"] = addr.group(1)
        self._dbus_pid = int(pid.group(1)) if pid else None
        launcher = bus_launcher()
        if launcher:
            self._spawn([launcher, "--launch-immediately"], log_dir / "atspi.log", env)
            time.sleep(0.6)
        if shutil.which("gsettings") and not self.own_home:  # gsettings would change your own settings
            subprocess.run(["gsettings", "set", "org.gnome.desktop.interface", "toolkit-accessibility", "true"],
                           env=env, capture_output=True, timeout=10)
            # GTK 3 apps read the same choice from GSettings (see file_chooser_in_home)
            subprocess.run(["gsettings", "set", "org.gtk.Settings.FileChooser", "startup-mode", "cwd"],
                           env=env, capture_output=True, timeout=10)
        for wm in ("openbox", "xfwm4", "metacity"):  # a window manager gives windows focus; optional
            if shutil.which(wm):
                self._spawn([wm], log_dir / "wm.log", env)
                break
        self.env = env
        return env

    def _spawn(self, cmd: list[str], log: Path, env: dict[str, str]) -> None:
        self._procs.append(subprocess.Popen(cmd, stdout=log.open("ab"), stderr=subprocess.STDOUT, env=env,
                                            start_new_session=True, preexec_fn=die_with_parent))

    def stop(self) -> None:
        for p in reversed(self._procs):
            if p.poll() is None:
                p.terminate()
                try:
                    p.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    p.kill()
        self._procs.clear()
        if self._dbus_pid:
            try:
                os.kill(self._dbus_pid, signal.SIGTERM)
            except OSError:
                pass
            self._dbus_pid = None
