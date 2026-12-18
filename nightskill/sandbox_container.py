"""The sandbox desktop of the Docker stack, alone: what `nightskill learn APP --lite --sandbox` runs the app in.

    nightskill learn calculator --lite --sandbox     the app runs in a container, not on this computer
    nightskill daemon --sandbox --port 7001          keep one up for the learned tools

The container is the stack's `desktop` service (docker/desktop/Dockerfile): one X display with its own HOME, D-Bus
and accessibility bus, a browser for web apps, LibreOffice and a few small apps. It sees none of this computer's
files and listens on 127.0.0.1 only. The image is built once from the files that ship with nightskill. An app that
is not in it is installed with apt inside the container (never on this computer) and kept in a local image, so the
next run and the learned tools find it.
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
from typing import Any, Callable

import httpx

from nightskill import __version__
from nightskill.errors import Problem

HERE = Path(__file__).resolve().parent
BASE_IMAGE = f"nightskill-desktop:{__version__}"
LOCAL_IMAGE = f"nightskill-desktop:{__version__}-apps"  # the base image and the apps installed in it
PACKAGE_RE = re.compile(r"^[a-z0-9][a-z0-9+.-]{1,62}$")


class SandboxError(Problem):
    """A problem with the sandbox container, with what to do."""


def _docker(*args: str, timeout: float = 120, check: bool = False) -> subprocess.CompletedProcess[str]:
    try:
        res = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout)
    except FileNotFoundError as exc:
        raise SandboxError("Docker is not installed", "install Docker (docs.docker.com/get-docker), or leave out "
                           "--sandbox to run the app on a private desktop here") from exc
    except subprocess.TimeoutExpired as exc:
        raise SandboxError(f"docker {args[0]} did not answer in {int(timeout)} seconds",
                           "check that Docker is running (docker info)") from exc
    if check and res.returncode != 0:
        raise SandboxError(f"docker {args[0]} failed: {(res.stderr or res.stdout).strip()[-400:]}",
                           "check that Docker is running (docker info)")
    return res


def docker_problem() -> str | None:
    """Why Docker cannot run the sandbox here, or None."""
    if shutil.which("docker") is None:
        return "Docker is not installed"
    res = _docker("info", "--format", "{{.ServerVersion}}", timeout=30)
    if res.returncode != 0:
        err = (res.stderr or "").strip().splitlines()
        return "Docker is not running" + (f" ({err[-1][:200]})" if err else "")
    return None


def require_docker() -> None:
    if problem := docker_problem():
        raise SandboxError(problem, "start Docker (or install it: docs.docker.com/get-docker), or leave out --sandbox "
                           "to learn the app on a private desktop on this computer")


def image_exists(image: str) -> bool:
    return _docker("image", "inspect", image, timeout=30).returncode == 0


def image() -> str:
    """The image a sandbox starts from: NIGHTSKILL_SANDBOX_IMAGE, else the one with the apps installed so far,
    else the base image."""
    if env := os.environ.get("NIGHTSKILL_SANDBOX_IMAGE"):
        return env
    return LOCAL_IMAGE if image_exists(LOCAL_IMAGE) else BASE_IMAGE


def build_files() -> Path:
    """The folder with docker/desktop (the Dockerfile and its scripts): the checkout's, or the copy in the wheel."""
    for root in (HERE.parent, HERE / "_docker_root"):
        if (root / "docker" / "desktop" / "Dockerfile").is_file():
            return root
    raise SandboxError("the sandbox image files are missing from this install (docker/desktop)",
                       'reinstall nightskill (pip install -U "nightskill[lite]"), or use a checkout of the repository')


def build_context(dest: Path) -> Path:
    """A build context with what the Dockerfile copies: docker/desktop and the slot daemon's code."""
    root = build_files()
    shutil.copytree(root / "docker" / "desktop", dest / "docker" / "desktop")
    pkg = dest / "nightskill"
    pkg.mkdir(parents=True)
    shutil.copy2(HERE / "__init__.py", pkg / "__init__.py")
    ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
    shutil.copytree(HERE / "drivers", pkg / "drivers", ignore=ignore)
    shutil.copytree(HERE / "sandbox", pkg / "sandbox", ignore=ignore)
    return dest


def ensure_image(say: Callable[[str], None] = print, build: Callable[[list[str]], int] | None = None) -> str:
    """The sandbox image, built first when this computer does not have it (a few minutes, once per version)."""
    require_docker()
    img = image()
    if image_exists(img):
        return img
    say(f"Building the sandbox image {BASE_IMAGE} (once per nightskill version; it takes a few minutes)...")
    with tempfile.TemporaryDirectory(prefix="nightskill-image-") as tmp:
        ctx = build_context(Path(tmp))
        cmd = ["docker", "build", "-t", BASE_IMAGE, "-f", str(ctx / "docker" / "desktop" / "Dockerfile"), str(ctx)]
        code = (build or _stream)(cmd)
    if code != 0:
        raise SandboxError(f"building the sandbox image failed (docker build exit code {code})",
                           "see the output above; check the network, then run the command again")
    return BASE_IMAGE


def ca_bundle() -> Path | None:
    """The CA bundle this computer's environment names (NIGHTSKILL_CA_BUNDLE, SSL_CERT_FILE, ...), if any."""
    from nightskill.sandbox.trust import BUNDLE_VARS

    for var in BUNDLE_VARS:
        if (v := os.environ.get(var)) and Path(v).is_file():
            return Path(v).resolve()
    return None


def _stream(cmd: list[str]) -> int:
    """Runs a command with its output on this terminal (docker build shows its own progress)."""
    return subprocess.run(cmd).returncode


class Sandbox:
    """One running sandbox container: its slot daemon on 127.0.0.1:`port`, its screen (noVNC) on `vnc_port`."""

    def __init__(self, port: int, vnc_port: int | None = None, name: str | None = None) -> None:
        self.port = port
        self.vnc_port = vnc_port
        self.name = name or f"nightskill-sandbox-{port}"
        self.image = ""

    @property
    def url(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def start(self, img: str | None = None, timeout: float = 120) -> Sandbox:
        self.image = img or image()
        _docker("rm", "-f", self.name, timeout=60)  # one left by a run that was killed
        args = ["run", "-d", "--name", self.name, "--shm-size", "1g", "-e", "DESKTOP_SLOTS=1",
                "--label", "nightskill.sandbox=1", "-p", f"127.0.0.1:{self.port}:7001"]
        if self.vnc_port:
            args += ["-p", f"127.0.0.1:{self.vnc_port}:6081"]
        if bundle := ca_bundle():  # behind a proxy that re-signs HTTPS, the browser in the box trusts its CA too
            args += ["-v", f"{bundle}:/etc/nightskill/ca-bundle.pem:ro", "-e",
                     "NIGHTSKILL_CA_BUNDLE=/etc/nightskill/ca-bundle.pem"]
        _docker(*args, self.image, timeout=120, check=True)
        self.wait(timeout)
        return self

    def wait(self, timeout: float = 120) -> None:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            try:
                if httpx.get(f"{self.url}/health", timeout=3).status_code == 200:
                    return
            except httpx.HTTPError:
                pass
            if not self.running():
                logs = _docker("logs", "--tail", "20", self.name).stdout.strip()
                raise SandboxError("the sandbox container stopped while starting" + (f": {logs[-400:]}" if logs else ""),
                                   f"see docker logs {self.name}")
            time.sleep(1)
        raise SandboxError(f"the sandbox did not answer on {self.url} in {int(timeout)} seconds",
                           f"see docker logs {self.name}")

    def running(self) -> bool:
        res = _docker("inspect", "-f", "{{.State.Running}}", self.name, timeout=30)
        return res.returncode == 0 and res.stdout.strip() == "true"

    def stop(self) -> None:
        _docker("rm", "-f", self.name, timeout=60)

    def _post(self, path: str, body: dict[str, Any], timeout: float = 60) -> Any:
        r = httpx.post(f"{self.url}{path}", json=body, timeout=timeout)
        if r.status_code >= 400:
            try:
                detail = r.json().get("detail")
            except ValueError:
                detail = r.text
            raise SandboxError(f"the sandbox could not {path.strip('/').replace('/', ' ')}: {str(detail)[:400]}",
                               "see the message; an app that is not packaged for Debian cannot be installed this way")
        return r.json()

    def can_run(self, app: dict[str, Any]) -> tuple[bool, str]:
        res = self._post("/check", {"app": app})
        return bool(res.get("available")), str(res.get("reason") or "")

    def search(self, query: str) -> list[dict[str, Any]]:
        """Debian packages for an app's name, as the sandbox's apt sees them."""
        words = [w for w in re.split(r"[^a-z0-9+.-]+", query.lower()) if w]
        # "gnome mines" names the package gnome-mines, not gnome
        return self._post("/apps/search", {"terms": [" ".join(words)], "names": ["-".join(words)]}, timeout=600)

    def installed(self) -> list[dict[str, Any]]:
        """The apps (menu entries) the container has."""
        r = httpx.get(f"{self.url}/apps/installed", timeout=60)
        return list(r.json()) if r.status_code == 200 else []

    def install(self, package: str) -> list[dict[str, Any]]:
        """Installs a Debian package in the container; returns the apps (menu entries) it added."""
        if not PACKAGE_RE.match(package):
            raise SandboxError(f"{package!r} is not a Debian package name", "pick a package from the list")
        res = self._post("/apps/install", {"package": package}, timeout=1200)
        apps = list(res.get("new_apps") or [])
        if not apps:  # it was there already: its menu entries by name
            want = package.split("-")[0]
            apps = [a for a in self.installed()
                    if want in (a.get("program") or "").lower() or want in (a.get("desktop_id") or "").lower()]
        return apps

    def keep(self) -> str:
        """Saves the container with what was installed in it as the local image the next sandboxes start from."""
        _docker("commit", "--change", 'ENTRYPOINT ["/opt/desktop/start.sh"]', "--change", "USER sandbox",
                self.name, LOCAL_IMAGE, timeout=600, check=True)
        return LOCAL_IMAGE

    def __enter__(self) -> Sandbox:
        return self

    def __exit__(self, *exc: object) -> None:
        self.stop()


def describe_package(p: dict[str, Any]) -> str:
    summary = (p.get("summary") or "").strip()
    return f"{p['package']}: install it in the sandbox (apt)" + (f", {summary}" if summary else "")

