"""The library that shows Java apps crashes them before version 0.44: nightskill says so and installs the fixed one."""

import hashlib
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from nightskill import java_bridge as J


def system(monkeypatch: pytest.MonkeyPatch, version: str, candidate: str = "0.40.0-3build2", arch: str = "amd64", libs: bool = True) -> dict[str, str]:
    now = {"version": version}

    def out(*cmd: str) -> str:
        if cmd[0] == "apt-cache":
            return f"libatk-wrapper-java-jni:\n  Installed: x\n  Candidate: {candidate}\n"
        if cmd[0] == "dpkg":
            return arch
        if cmd[-1] == "libatk1.0-0t64":
            return "installed" if libs else ""
        return f"installed {now['version']}" if now["version"] else ""

    monkeypatch.setattr(J, "_out", out)
    return now


def test_which_versions_crash(monkeypatch: pytest.MonkeyPatch) -> None:
    for version, bad in (("0.40.0-3build2", True), ("0.38.0-1", True), ("0.44.0-1", False), ("1.0-1", False), ("", False)):
        system(monkeypatch, version)
        assert bool(J.old()) is bad, version


def test_a_java_app_is_known_by_its_command_or_its_script(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    script, other = tmp_path / "planner", tmp_path / "gedit"
    script.write_text('#!/bin/sh\nexec java -cp planner.jar Main "$@"\n')
    other.write_text("#!/bin/sh\nJAVA_HOME=$(helper -h office-java)\nskip=*/java,*/gij\nexec office\n")
    for f in (script, other):
        f.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path), prepend=":")
    assert J.is_java("java -jar x.jar") and J.is_java("/opt/app/bin/app -jar /opt/app/app.jar") and J.is_java("planner --new")
    assert not J.is_java("gedit") and not J.is_java("") and not J.is_java("no-such-program")


def test_the_note_is_only_for_a_java_app_with_an_old_bridge(monkeypatch: pytest.MonkeyPatch) -> None:
    system(monkeypatch, "0.40.0-3build2")
    assert "doctor --fix" in J.crash_note("java -jar x.jar") and J.crash_note("no-such-program") == ""
    system(monkeypatch, "0.40.0-3build2", libs=False)  # a system the packages do not fit: nothing is promised
    assert J.crash_note("java -jar x.jar") and "doctor" not in J.crash_note("java -jar x.jar") and not J.can_update()
    system(monkeypatch, "0.44.0-1")
    assert J.crash_note("java -jar x.jar") == ""


def test_the_systems_own_package_is_used_when_it_is_good(monkeypatch: pytest.MonkeyPatch) -> None:
    now, ran = system(monkeypatch, "0.40.0-3build2", candidate="0.44.0-1"), []

    def run(cmd: list[str]) -> Any:
        ran.append(cmd)
        now["version"] = "0.44.0-1"
        return SimpleNamespace(returncode=0)

    assert J.update(run) == "libatk-wrapper-java 0.44.0-1 is installed"
    assert ran[0][-2:] == list(J.PACKAGES)


def test_only_the_expected_files_are_installed(monkeypatch: pytest.MonkeyPatch) -> None:
    import httpx

    now, asked, seen = system(monkeypatch, "0.40.0-3build2"), [], []

    def get(url: str, **_: Any) -> httpx.Response:
        asked.append(url.rsplit("/", 1)[-1])
        return httpx.Response(200, content=b"a package", request=httpx.Request("GET", url))

    def run(cmd: list[str]) -> Any:
        seen.extend(Path(f).name for f in cmd if f.endswith(".deb") and Path(f).read_bytes() == b"a package")
        now["version"] = "0.44.0-1"
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(httpx, "get", get)
    with pytest.raises(RuntimeError, match="not the file that was expected"):
        J.update(run)
    assert not seen
    asked.clear()
    monkeypatch.setattr(J, "DEBS", {n: hashlib.sha256(b"a package").hexdigest() for n in J.DEBS})
    assert "0.44.0-1" in J.update(run)
    assert seen == asked == ["libatk-wrapper-java_0.44.0-1_all.deb", "libatk-wrapper-java-jni_0.44.0-1_amd64.deb"]
    system(monkeypatch, "0.40.0-3build2", arch="riscv64")
    with pytest.raises(RuntimeError, match="no fixed package"):
        J.update(run)
