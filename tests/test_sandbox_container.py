"""`learn --sandbox`: the sandbox desktop container alone (nightskill/sandbox_container.py), and the apt installs
of lite mode: in the container, or on this computer with sudo asking for the password on the terminal."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

from nightskill import app_lookup as L
from nightskill import cli
from nightskill import sandbox_container as SC
from nightskill.lite import LiteOptions, check_slot

ROOT = Path(__file__).resolve().parent.parent
runner = CliRunner()


def _done(code: int = 0, out: str = "") -> subprocess.CompletedProcess[str]:
    return subprocess.CompletedProcess([], code, out, "")


def test_the_build_context_has_everything_the_dockerfile_copies(tmp_path: Path) -> None:
    ctx = SC.build_context(tmp_path / "ctx")
    dockerfile = (ctx / "docker" / "desktop" / "Dockerfile").read_text()
    sources = [w for line in dockerfile.splitlines() if line.startswith("COPY ") for w in line.split()[1:-1]]
    assert sources
    for src in sources:
        assert (ctx / src).exists(), src
    assert (ctx / "nightskill" / "sandbox" / "daemon.py").is_file()
    assert not list(ctx.rglob("__pycache__"))


def test_the_wheel_ships_the_image_files() -> None:
    text = (ROOT / "pyproject.toml").read_text()
    assert '"docker/desktop" = "nightskill/_docker_root/docker/desktop"' in text
    assert '"/docker/desktop"' in text


def test_the_image_is_built_once_when_missing(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[str, ...]] = []

    def docker(*args: str, **kw: Any) -> subprocess.CompletedProcess[str]:
        calls.append(args)
        return _done(1 if args[:2] == ("image", "inspect") else 0)

    monkeypatch.setattr(SC, "_docker", docker)
    monkeypatch.setattr(SC.shutil, "which", lambda name: "/usr/bin/docker")
    monkeypatch.delenv("NIGHTSKILL_SANDBOX_IMAGE", raising=False)
    built: list[list[str]] = []
    assert SC.ensure_image(lambda m: None, build=lambda cmd: built.append(cmd) or 0) == SC.BASE_IMAGE
    assert built[0][:4] == ["docker", "build", "-t", SC.BASE_IMAGE]
    with pytest.raises(SC.SandboxError, match="exit code 2"):
        SC.ensure_image(lambda m: None, build=lambda cmd: 2)


def test_without_docker_the_fix_says_what_to_do(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(SC.shutil, "which", lambda name: None)
    with pytest.raises(SC.SandboxError) as err:
        SC.require_docker()
    assert "not installed" in err.value.what and "--sandbox" in err.value.fix


def test_a_sandbox_listens_on_localhost_and_trusts_the_proxy_ca(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    bundle = tmp_path / "ca.pem"
    bundle.write_text("x")
    monkeypatch.setenv("NIGHTSKILL_CA_BUNDLE", str(bundle))
    runs: list[tuple[str, ...]] = []
    monkeypatch.setattr(SC, "_docker", lambda *a, **kw: runs.append(a) or _done())
    monkeypatch.setattr(SC.Sandbox, "wait", lambda self, timeout=120: None)
    box = SC.Sandbox(7299, vnc_port=6099).start("img:1")
    run = next(a for a in runs if a[0] == "run")
    assert run[-1] == "img:1" and "127.0.0.1:7299:7001" in run and "127.0.0.1:6099:6081" in run
    assert f"{bundle}:/etc/nightskill/ca-bundle.pem:ro" in run
    assert "NIGHTSKILL_CA_BUNDLE=/etc/nightskill/ca-bundle.pem" in run
    assert box.url == "http://127.0.0.1:7299" and box.name == "nightskill-sandbox-7299"


def test_a_desktop_app_in_the_sandbox_is_not_checked_on_this_computer() -> None:
    assert check_slot("calculator-macos", LiteOptions(sandbox=True)) is True
    assert check_slot("todo", LiteOptions(sandbox=True)) is False


def test_apt_packages_the_name_may_mean(monkeypatch: pytest.MonkeyPatch) -> None:
    def run(cmd: list[str], **kw: Any) -> subprocess.CompletedProcess[str]:
        if cmd[:2] == ["apt-cache", "show"]:
            return _done(0, "Package: gnome-mines\nDescription: minesweeper\n")
        return _done(0, "gnome-mines-data - data\ngnome-mines - minesweeper\nlibmines-dev - dev\nmines - other\n")

    monkeypatch.setattr(L.sys, "platform", "linux")
    monkeypatch.setattr(L.shutil, "which", lambda name: "/usr/bin/" + name)
    monkeypatch.setattr(L.subprocess, "run", run)
    from nightskill.sandbox import local_apps

    monkeypatch.setattr(local_apps, "is_installed", lambda p: p == "mines")
    found = L.apt_candidates("gnome mines")
    assert [p["package"] for p in found][0] == "gnome-mines"
    assert found[0]["summary"] == "minesweeper"
    assert "mines" not in [p["package"] for p in found] and "libmines-dev" not in [p["package"] for p in found]
    assert L.apt_candidates("!!") == []


def test_apt_on_this_computer_asks_sudo_on_the_terminal(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: list[list[str]] = []
    monkeypatch.setattr(L.os, "geteuid", lambda: 1000)
    assert L.apt_install_here(["xvfb", "gnome-mines"], run=lambda cmd: seen.append(cmd) or _done(0)) == 0
    assert seen[0] == ["sudo", "apt-get", "install", "-y", "--no-install-recommends", "xvfb", "gnome-mines"]
    monkeypatch.setattr(L.os, "geteuid", lambda: 0)
    L.apt_install_here("xvfb", run=lambda cmd: seen.append(cmd) or _done(0))
    assert seen[1][0] == "apt-get"
    with pytest.raises(ValueError):
        L.apt_install_here("x; rm -rf /", run=lambda cmd: _done(0))


def test_the_apps_an_install_added(monkeypatch: pytest.MonkeyPatch) -> None:
    old = {"desktop_id": "a.desktop", "name": "A", "program": "a"}
    mines = {"desktop_id": "org.gnome.Mines.desktop", "name": "Mines", "program": "gnome-mines"}
    monkeypatch.setattr(L, "installed_here", lambda: [old, mines])
    assert L.new_entries([old], "gnome-mines") == [mines]
    assert L.new_entries([old, mines], "gnome-mines") == [mines]  # there already: by its name


def test_learn_sandbox_is_lite_with_the_app_in_the_container(monkeypatch: pytest.MonkeyPatch) -> None:
    import nightskill.lite as lite

    got: dict[str, Any] = {}
    monkeypatch.setattr(lite, "run_lite", lambda target, opts, console: got.update(target=target, opts=opts)
                        or {"status": "done", "app": target, "outputs": "x"})
    monkeypatch.setattr(cli, "_host_ready", lambda *a: pytest.fail("the sandbox installs nothing here"))
    res = runner.invoke(cli.app, ["learn", "calculator", "--sandbox"])
    assert res.exit_code == 0, res.output
    assert got["target"] == "calculator" and got["opts"].sandbox and not got["opts"].use_screen


def test_a_private_desktop_gets_what_it_lacks_with_sudo(monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill import private_desktop as PD
    from nightskill.sandbox import daemon

    monkeypatch.setattr("nightskill.lite.host_platform", lambda: "linux")
    monkeypatch.setattr("shutil.which", lambda n: "/x/" + n)
    monkeypatch.setattr(PD, "problems", lambda: ["xvfb", "python3-pyatspi"])
    monkeypatch.setattr(daemon, "missing_programs", lambda launch: ["galculator"])
    monkeypatch.setattr(L, "apt_has", lambda p: True)
    from nightskill.sandbox import local_apps

    monkeypatch.setattr(local_apps, "is_installed", lambda p: False)
    installs: list[list[str]] = []
    monkeypatch.setattr(L, "apt_install_here", lambda pkgs: installs.append(pkgs) or 0)
    cli._host_ready("calculator", yes=True)
    assert installs == [["xvfb", "python3-pyatspi", "python3-gi", "libatk-adaptor", "galculator"]]
    monkeypatch.setattr(PD, "problems", lambda: [])
    monkeypatch.setattr(daemon, "missing_programs", lambda launch: [])
    cli._host_ready("calculator", yes=True)
    assert len(installs) == 1  # nothing missing: nothing asked


def test_a_name_that_is_an_apt_package_is_installed_here_after_a_yes(monkeypatch: pytest.MonkeyPatch) -> None:
    async def no_web(q: str) -> list[Any]:
        return []

    entry = {"desktop_id": "org.gnome.Mines.desktop", "name": "Mines", "program": "gnome-mines",
             "launch": "gnome-mines"}
    monkeypatch.setattr("nightskill.lite.host_platform", lambda: "linux")
    monkeypatch.setattr(L, "desktop_candidates", lambda q: [])
    monkeypatch.setattr(L, "web_candidates", no_web)
    monkeypatch.setattr(L, "apt_candidates", lambda q: [{"kind": "apt", "package": "gnome-mines", "summary": "game"}])
    monkeypatch.setattr(L, "installed_here", lambda: [])
    installs: list[Any] = []
    monkeypatch.setattr(L, "apt_install_here", lambda p: installs.append(p) or 0)
    monkeypatch.setattr(L, "new_entries", lambda before, p: [entry])
    saved: list[Any] = []
    monkeypatch.setattr(L, "save_desktop", lambda e, platform=None: saved.append(e) or "gnome-mines")
    assert cli._resolve_app("zzmines", lite=True, yes=True) == "gnome-mines"
    assert installs == ["gnome-mines"] and saved == [entry]


class FakeBox:
    started: list[FakeBox] = []

    def __init__(self, port: int, vnc_port: int | None = None) -> None:
        self.port, self.stopped, self.kept, self.installs = port, False, False, []
        FakeBox.started.append(self)

    def start(self, img: str) -> FakeBox:
        return self

    def installed(self) -> list[dict[str, Any]]:
        return []

    def search(self, q: str) -> list[dict[str, Any]]:
        return [{"package": "gnumeric-doc", "summary": "docs", "exact": False, "installed": False},
                {"package": "zzcalc", "summary": "a spreadsheet", "exact": True, "installed": False}]

    def install(self, pkg: str) -> list[dict[str, Any]]:
        self.installs.append(pkg)
        return [{"desktop_id": "zzcalc.desktop", "name": "ZZ Calc", "program": "zzcalc", "launch": "zzcalc"}]

    def keep(self) -> str:
        self.kept = True
        return "nightskill-desktop:x-apps"

    def stop(self) -> None:
        self.stopped = True


def test_learn_sandbox_installs_a_package_in_the_container_and_keeps_it(monkeypatch: pytest.MonkeyPatch) -> None:
    async def no_web(q: str) -> list[Any]:
        return []

    monkeypatch.setattr(SC, "ensure_image", lambda say: "img")
    monkeypatch.setattr(SC, "Sandbox", FakeBox)
    monkeypatch.setattr(L, "web_candidates", no_web)
    monkeypatch.setattr(L, "apt_install_here", lambda p: pytest.fail("nothing is installed on this computer"))
    saved: list[Any] = []
    monkeypatch.setattr(L, "save_desktop", lambda e, platform=None: saved.append((e["program"], platform)) or "zzcalc")
    FakeBox.started.clear()
    assert cli._resolve_app("zzcalc", lite=True, yes=True, sandbox=True) == "zzcalc"
    box = FakeBox.started[0]
    assert box.installs == ["zzcalc"] and box.kept and box.stopped  # the exact name first
    assert saved == [("zzcalc", "linux")]


def test_daemon_sandbox_is_documented() -> None:
    res = runner.invoke(cli.app, ["daemon", "--help"])
    assert "--sandbox" in re.sub(r"\x1b\[[0-9;]*m", "", res.output)


def test_behind_a_proxy_the_build_gets_its_ca_as_a_secret(tmp_path: Path) -> None:
    ca = tmp_path / "ca.pem"
    cmd = SC.build_command(tmp_path, ca)
    assert cmd[cmd.index("--secret") + 1] == f"id=proxy_ca,src={ca}" and cmd[-1] == str(tmp_path)
    assert "--secret" not in SC.build_command(tmp_path, None)


def test_a_failed_build_says_what_to_do() -> None:
    out = "Could not fetch URL https://pypi.org/simple/fastapi/: [SSL: CERTIFICATE_VERIFY_FAILED] self-signed"
    assert "set NIGHTSKILL_CA_BUNDLE" in SC.build_fix(out, None)
    assert "/x/ca.pem do not include its CA" in SC.build_fix(out, Path("/x/ca.pem"))
    assert "buildx" in SC.build_fix("ERROR: BuildKit is enabled but the buildx component is missing", None)
    assert "check the network" in SC.build_fix("E: Unable to locate package", None)


def test_the_build_trusts_the_secret_ca_and_keeps_nothing(tmp_path: Path) -> None:
    script = ROOT / "docker" / "with-proxy-ca.sh"
    show = 'echo "$PIP_CERT|$NODE_EXTRA_CA_CERTS"; grep -c "BEGIN CERTIFICATE" "$PIP_CERT"'
    ca = tmp_path / "proxy.pem"
    ca.write_text("-----BEGIN CERTIFICATE-----\nAAAA\n-----END CERTIFICATE-----\n")
    res = subprocess.run(["sh", str(script), "sh", "-c", show], capture_output=True, text=True,
                         env={"PATH": "/usr/bin:/bin", "PROXY_CA_FILE": str(ca)})
    assert res.returncode == 0, res.stderr
    pem, extra = res.stdout.splitlines()[0].split("|")
    assert extra == str(ca) and int(res.stdout.splitlines()[1]) >= 1
    assert not Path(pem).exists()  # removed after the command
    res = subprocess.run(["sh", str(script), "sh", "-c", 'echo "[$PIP_CERT]"; exit 3'], capture_output=True, text=True,
                         env={"PATH": "/usr/bin:/bin", "PROXY_CA_FILE": str(tmp_path / "none")})
    assert res.stdout.strip() == "[]" and res.returncode == 3  # no secret: as it is, with its exit code


def test_every_image_build_can_get_the_proxy_ca() -> None:
    compose = (ROOT / "docker-compose.yml").read_text()
    builds = re.findall(r"dockerfile: (docker/[\w./-]+)", compose)
    assert len(builds) >= 4
    for df in builds:
        text = (ROOT / df).read_text()
        for line in re.findall(r"^RUN .*(?:\n\s+.*)*", text, re.M):
            if re.search(r"\b(pip install|npm ci|npm install|playwright install)\b", line):
                assert "--mount=type=secret,id=proxy_ca" in line and "with-proxy-ca" in line, (df, line[:80])
    assert compose.count("secrets: [proxy_ca]") == len(builds)
    assert "file: ${NIGHTSKILL_CA_BUNDLE:-./docker/desktop/no-ca-bundle.txt}" in compose


def test_packages_installed_already_are_not_offered_again(monkeypatch: pytest.MonkeyPatch) -> None:
    from nightskill import private_desktop as PD
    from nightskill.sandbox import daemon, local_apps

    monkeypatch.setattr("nightskill.lite.host_platform", lambda: "linux")
    monkeypatch.setattr("shutil.which", lambda n: "/x/" + n)
    monkeypatch.setattr(PD, "problems", lambda: ["python3-pyatspi"])  # installed, but for another Python
    monkeypatch.setattr(daemon, "missing_programs", lambda launch: [])
    monkeypatch.setattr(local_apps, "is_installed", lambda p: True)
    monkeypatch.setattr(L, "apt_install_here", lambda pkgs: pytest.fail("apt cannot help here"))
    cli._host_ready("calculator", yes=True)
