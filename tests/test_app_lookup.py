"""Finding an app by name on this computer and on the web, and the private desktop lite mode runs it on."""

import os
import plistlib
import shutil
import subprocess
import time
import sys
from pathlib import Path

import httpx
import pytest
import respx

from nightskill import app_lookup as L
from nightskill import private_desktop as PD
from nightskill.drivers import system_gi

SLACK = {"desktop_id": "slack", "name": "Slack", "generic_name": "", "comment": "Slack Desktop",
         "launch": "/usr/bin/slack", "program": "slack", "categories": ["Network"], "keywords": [], "wm_class": "Slack"}
CALC = {"desktop_id": "galculator", "name": "Galculator", "generic_name": "Scientific calculator",
        "comment": "Scientific calculator", "launch": "galculator", "program": "galculator", "categories": [],
        "keywords": ["calculator", "math"], "wm_class": ""}


def test_names_become_link_guesses() -> None:
    assert L.url_guesses("slack") == ["https://slack.com", "https://app.slack.com", "https://slack.io",
                                      "https://slack.app"]
    assert L.url_guesses("Slack.com") == ["https://slack.com"]
    assert L.url_guesses("trello.com/login") == ["https://trello.com/login"]
    assert L.url_guesses("google docs")[0] == "https://googledocs.com"
    assert L.url_guesses("!!!") == []


def test_apps_installed_here_by_name_typo_and_kind() -> None:
    entries = [SLACK, CALC]
    assert [c["title"] for c in L.desktop_candidates("slack", entries)] == ["Slack"]
    assert [c["title"] for c in L.desktop_candidates("slak", entries)] == ["Slack"]
    assert [c["title"] for c in L.desktop_candidates("calculator", entries)] == ["Galculator"]
    assert L.desktop_candidates("photoshop", entries) == []
    spec = L.desktop_spec(SLACK)
    assert spec["kind"] == "desktop" and spec["process"] == "slack" and spec["launch"] == "/usr/bin/slack"
    assert spec["wm_class"] == "Slack" and "Slack" in spec["goal"]
    with pytest.raises(ValueError, match="runs inside python3"):
        L.desktop_spec({**SLACK, "program": "python3"})


def test_snap_and_flatpak_menus_are_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    snap = tmp_path / "snap"
    snap.mkdir()
    (snap / "slack_slack.desktop").write_text(
        "[Desktop Entry]\nName=Slack\nExec=env BAMF_DESKTOP_FILE_HINT=/x /snap/bin/slack %U\nType=Application\n")
    from nightskill.sandbox import local_apps

    monkeypatch.setattr(local_apps, "DESKTOP_DIRS", ())
    monkeypatch.setattr(L, "EXTRA_DESKTOP_DIRS", (str(snap),))
    [e] = L._linux_entries()
    assert e["name"] == "Slack" and e["program"] == "slack" and "/snap/bin/slack" in e["launch"]


def test_mac_applications_folder(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    app = tmp_path / "Slack.app" / "Contents"
    app.mkdir(parents=True)
    (app / "Info.plist").write_bytes(plistlib.dumps({"CFBundleName": "Slack", "CFBundleExecutable": "Slack",
                                                     "CFBundleIdentifier": "com.tinyspeck.slackmacgap"}))
    monkeypatch.setattr(L, "MAC_DIRS", (str(tmp_path),))
    [e] = L._mac_entries()
    assert e["name"] == "Slack" and e["program"] == "Slack" and e["launch"].startswith('open -a "')
    assert e["bundle_id"] == "com.tinyspeck.slackmacgap"


@respx.mock
async def test_web_apps_from_the_model_only_when_the_link_answers(monkeypatch: pytest.MonkeyPatch) -> None:
    async def model(q: str) -> list:
        return [L.WebGuess(url="https://app.slack.com", title="Slack", login=True),
                L.WebGuess(url="https://gone.example", title="Gone")]

    monkeypatch.setattr(L, "_model_guesses", model)
    respx.get("https://app.slack.com").mock(return_value=httpx.Response(200, text="sign in"))
    respx.get("https://gone.example").mock(return_value=httpx.Response(404))
    assert await L.web_candidates("slack") == [{"kind": "web", "title": "Slack", "url": "https://app.slack.com",
                                                "login": True}]
    assert await L.web_candidates("https://already.a.link") == []


@respx.mock
async def test_without_a_model_the_guesses_are_tried(monkeypatch: pytest.MonkeyPatch) -> None:
    async def broken(q: str) -> list:
        raise RuntimeError("no model provider")

    monkeypatch.setattr(L, "_model_guesses", broken)
    respx.get("https://regex101.com").mock(return_value=httpx.Response(200))
    respx.get(url__regex=r"https://(app\.regex101\.com|regex101\.io|regex101\.app)").mock(side_effect=httpx.ConnectError("x"))
    [c] = await L.web_candidates("regex101")
    assert c["url"] == "https://regex101.com" and L.describe(c) == "regex101 on the web: https://regex101.com"


def test_the_systems_pygobject_is_found_for_the_same_python(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    good = tmp_path / "dist"
    (good / "gi").mkdir(parents=True)
    (good / "gi" / "_gi.cpython-312-x86_64-linux-gnu.so").write_bytes(b"")
    monkeypatch.setattr(system_gi, "SYSTEM_DIRS", (str(good), str(tmp_path / "none")))
    assert system_gi.system_dirs(minor=12) == [str(good)]
    assert system_gi.system_dirs(minor=13) == []  # another version's build would not load


def test_nightskill_on_another_python_than_the_systems_is_told_the_command(
        tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """uv tool install takes the newest Python, and the accessibility packages are made for the system's own."""
    (tmp_path / "dist" / "gi").mkdir(parents=True)
    (tmp_path / "dist" / "gi" / "_gi.cpython-312-x86_64-linux-gnu.so").write_bytes(b"")
    monkeypatch.setattr(system_gi, "SYSTEM_DIRS", (str(tmp_path / "dist"),))
    monkeypatch.setattr(system_gi.os.path, "exists", lambda p: True)
    assert system_gi.system_python(minor=12) is None
    assert system_gi.system_python(minor=13) == (12, "/usr/bin/python3.12")
    monkeypatch.setattr(system_gi, "system_python", lambda: (12, "/usr/bin/python3.12"))
    monkeypatch.setattr(sys, "prefix", str(tmp_path))
    (tmp_path / "uv-receipt.toml").write_text('[tool]\nrequirements = [{ name = "nightskill", extras = ["demo"] }]\n')
    fix = PD.fix_for(["python3-pyatspi"])
    assert fix.endswith('uv tool install --reinstall --python /usr/bin/python3.12 "nightskill[demo]"') and "apt" not in fix
    (tmp_path / "uv-receipt.toml").unlink()
    (tmp_path / "pipx_metadata.json").write_text("{}")
    assert PD.fix_for(["python3-pyatspi"]).endswith("pipx reinstall --python /usr/bin/python3.12 nightskill")
    assert PD.fix_for(["xvfb", "python3-pyatspi"]).startswith("install them once: sudo apt install")


def test_what_a_private_desktop_needs(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setattr(shutil, "which", lambda p: None if p == "Xvfb" else "/usr/bin/" + p)
    monkeypatch.setattr(PD, "bus_launcher", lambda: None)
    monkeypatch.setattr(PD, "pyatspi_ok", lambda python=None: False)
    missing = PD.problems()
    assert missing == ["xvfb", "at-spi2-core", "python3-pyatspi"]
    monkeypatch.setattr(system_gi, "system_python", lambda: None)
    fix = PD.fix_for(missing)
    assert fix.startswith("install them once: sudo apt install xvfb") and "PyGObject" in fix


@pytest.mark.skipif(not sys.platform.startswith("linux") or PD.problems() != [] or not shutil.which("xdpyinfo"),
                    reason="needs xvfb, dbus-x11, at-spi2-core, xdotool, pyatspi and xdpyinfo")
def test_a_private_desktop_starts_and_stops(tmp_path: Path) -> None:
    desk = PD.PrivateDesktop()
    env = desk.start(tmp_path / "home")
    try:
        assert env["DISPLAY"] == desk.display and env["HOME"] == str(tmp_path / "home")
        assert env["DBUS_SESSION_BUS_ADDRESS"] and env["GTK_MODULES"] == "gail:atk-bridge"
        assert "WAYLAND_DISPLAY" not in env
        assert subprocess.run(["xdpyinfo", "-display", desk.display], capture_output=True).returncode == 0
        assert desk.display != os.environ.get("DISPLAY")
    finally:
        desk.stop()
    assert subprocess.run(["xdpyinfo", "-display", desk.display], capture_output=True).returncode != 0


@pytest.mark.skipif(not sys.platform.startswith("linux") or PD.problems() != [] or not shutil.which("xdpyinfo"),
                    reason="needs xvfb, dbus-x11, at-spi2-core, xdotool, pyatspi and xdpyinfo")
def test_a_killed_nightskill_leaves_no_private_desktop_behind(tmp_path: Path) -> None:
    code = ("import sys, time; from pathlib import Path; from nightskill.private_desktop import PrivateDesktop\n"
            "d = PrivateDesktop(); d.start(Path(sys.argv[1])); print(d.display, flush=True); time.sleep(60)")
    proc = subprocess.Popen([sys.executable, "-c", code, str(tmp_path / "home")], stdout=subprocess.PIPE, text=True)
    display = proc.stdout.readline().strip()
    assert display.startswith(":")
    assert subprocess.run(["xdpyinfo", "-display", display], capture_output=True).returncode == 0
    proc.kill()  # kill -9: no finally, no atexit
    proc.wait()
    for _ in range(50):
        if subprocess.run(["xdpyinfo", "-display", display], capture_output=True).returncode != 0:
            break
        time.sleep(0.1)
    else:
        raise AssertionError(f"the private display {display} outlived the process that started it")
