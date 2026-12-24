"""The library that shows a Java app's controls to nightskill (libatk-wrapper-java). Its versions before 0.44 free a control
they still announce, and take the app down with them: OpenRocket closed about once in four runs of five simulations.
Ubuntu 24.04 still has such a version, so nightskill offers the fixed packages, after a yes."""

from __future__ import annotations

import hashlib
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

PACKAGES = ("libatk-wrapper-java", "libatk-wrapper-java-jni")
FIXED = (0, 44)
URL = "https://launchpad.net/ubuntu/+archive/primary/+files/"
# Ubuntu's own packages of the fixed version, with their SHA-256: a file that differs is not installed.
DEBS = {
    "libatk-wrapper-java_0.44.0-1_all.deb": "2bbd07859accea28fd12dba49f114a7fce5ac288003a185ec0f3bfac6961c467",
    "libatk-wrapper-java-jni_0.44.0-1_amd64.deb": "aa3357f289158c78eba23cc8bf723040c135840897850ef845ac169c87a48bf0",
    "libatk-wrapper-java-jni_0.44.0-1_arm64.deb": "0e89f2da09279d2e0a0b68033b63bccf6410ea4ed8e184201c5ddb5bf92d7b31",
}
WHY = "closes Java apps at random, and what was not saved is lost"


def _out(*cmd: str) -> str:
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=30).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return ""


def _number(version: str) -> tuple[int, ...]:
    found = re.match(r"(?:\d+:)?(\d+)\.(\d+)", version)
    return tuple(int(n) for n in found.groups()) if found else ()


def installed() -> str:
    """The version of the bridge on this computer, "" without one (or without dpkg)."""
    status, _, version = _out("dpkg-query", "-W", "-f", "${db:Status-Status} ${Version}", PACKAGES[1]).partition(" ")
    return version if status == "installed" else ""


def old() -> str:
    """The installed version when it is one that crashes apps, else ""."""
    version = installed()
    return version if version and _number(version) < FIXED else ""


def is_java(launch: str) -> bool:
    """Whether a launch command starts a Java app: it says so, or its program is a script that does."""
    if re.search(r"\bjava\b|\.jar\b", launch):
        return True
    program = shutil.which((launch.split() or [""])[0])
    try:
        with open(program or "", "rb") as f:
            head = f.read(20000)
    except OSError:
        return False
    return head.startswith(b"#!") and re.search(rb"\.jar\b|^\s*(exec\s+)?(\S*/)?java\s", head, re.M) is not None


def _from_apt() -> bool:
    candidate = re.search(r"Candidate: (\S+)", _out("apt-cache", "policy", PACKAGES[1]))
    return bool(candidate) and _number(candidate.group(1)) >= FIXED


def _debs() -> list[str]:
    """The packages from Launchpad for this computer. They need the libraries of Ubuntu 24.04, Debian 13 or later."""
    arch = _out("dpkg", "--print-architecture")
    names = [n for n in DEBS if n.endswith(("_all.deb", f"_{arch}.deb"))]
    return names if len(names) == 2 and _out("dpkg-query", "-W", "-f", "${db:Status-Status}", "libatk1.0-0t64") == "installed" else []


def can_update() -> bool:
    return _from_apt() or bool(_debs())


def crash_note(launch: str) -> str:
    """What to do about a Java app that closed by itself: "" when its bridge is a good one, or it is another app."""
    if not is_java(launch) or not (version := old()):
        return ""
    return f"{PACKAGES[0]} {version} on this computer {WHY}" + (": `nightskill doctor --fix` updates it" if can_update() else "")


def update(run: Any = None) -> str:
    """Installs the fixed version with apt (sudo asks for the password here): this system's own when it has one, else
    Ubuntu's packages from Launchpad."""
    import httpx

    from nightskill.app_lookup import apt_install_here

    if _from_apt():
        code = apt_install_here(list(PACKAGES), run)
    else:
        if not (names := _debs()):
            raise RuntimeError("there is no fixed package for this system")
        with tempfile.TemporaryDirectory(prefix="nightskill-java-") as folder:
            Path(folder).chmod(0o755)  # apt reads the files as a user of its own
            files = []
            for name in names:
                data = httpx.get(URL + name, follow_redirects=True, timeout=60).raise_for_status().content
                if hashlib.sha256(data).hexdigest() != DEBS[name]:
                    raise RuntimeError(f"{name} is not the file that was expected, it was not installed")
                files.append(Path(folder) / name)
                files[-1].write_bytes(data)
            code = apt_install_here([str(f) for f in files], run)
    if code or old():
        raise RuntimeError(f"apt-get install failed (exit code {code})")
    return f"{PACKAGES[0]} {installed()} is installed"
