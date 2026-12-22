"""xdotool started once and kept open (drivers/xdo.py), against a stand-in that writes down what it reads."""

from __future__ import annotations

import shutil
import subprocess
import sys
import time

import pytest

from nightskill.drivers import xdo

STAND_IN = """
import os, sys
log = open(sys.argv[1], "a")
for line in iter(sys.stdin.readline, ""):
    line = line.strip()
    log.write(f"{os.getpid()} {line}\\n"); log.flush()
    if line == "getdisplaygeometry --shell": print("WIDTH=10\\nHEIGHT=20", flush=True)
    elif line.startswith("search"): print("41\\n42", flush=True)
    elif line == "windowactivate 7": print("half", flush=True); sys.exit(1)
    elif line == "key hang": import time; time.sleep(30)
"""


@pytest.fixture()
def kept(tmp_path):
    log = tmp_path / "log"
    x = xdo.Xdotool((sys.executable, "-c", STAND_IN, str(log)))

    def sent() -> list[tuple[str, str]]:
        return [(p, c) for p, c in (line.split(" ", 1) for line in log.read_text().splitlines()) if c != xdo.MARK]

    yield x, sent
    x.close()


def test_the_commands_of_a_step_share_one_process_and_answers_stay_apart(kept):
    x, sent = kept
    assert x.run(("search", "--class", "app")) == "41\n42"
    assert x.run(("mousemove", "1", "2")) == "" and x.run(("type", "--", "Arm chair")) == ""
    assert x.run(("search", "--class", "app")) == "41\n42"
    assert [c for _, c in sent()] == ["search --class app", "mousemove 1 2", "type -- 'Arm chair'", "search --class app"]


def test_what_finds_windows_never_types(kept):
    """xdotool sends keys to the window it found last, as events that many apps ignore."""
    x, sent = kept
    for args in (("search", "--class", "app"), ("key", "Escape"), ("getactivewindow",), ("click", "1")):
        x.run(args)
    search, key, active, click = (p for p, _ in sent())
    assert search == active and key == click and search != key


@pytest.mark.parametrize("text", ["", "a$HOME", "it's", 'say "x"', "a\nclick 1", "back\\slash", "# x", "ş"])
def test_a_text_its_script_mode_would_change_is_left_to_an_xdotool_of_its_own(kept, text):
    assert kept[0].run(("type", "--", text)) is None


def test_a_command_that_ends_it_is_not_sent_twice_and_the_next_one_works(kept):
    x, sent = kept
    assert x.run(("windowactivate", "7")) == "half"
    assert x.run(("click", "1")) == ""
    assert [c for _, c in sent()] == ["windowactivate 7", "click 1"]


def test_a_command_that_hangs_times_out_as_before(kept):
    x, _ = kept
    with pytest.raises(subprocess.TimeoutExpired):
        x.run(("key", "hang"), timeout=0.5)
    assert x.run(("click", "1")) == ""


def test_it_starts_anew_after_a_rest_and_on_another_display(kept, monkeypatch):
    x, sent = kept
    x.run(("click", "1"))
    x.run(("click", "1"))
    monkeypatch.setenv("DISPLAY", ":987")
    x.run(("click", "1"))
    monkeypatch.setattr(xdo, "IDLE_S", 0.01)
    time.sleep(0.05)
    x.run(("click", "1"))
    pids = [p for p, _ in sent()]
    assert pids[0] == pids[1] and len(set(pids)) == 3


def test_without_xdotool_the_caller_is_told():
    assert xdo.Xdotool(("no-such-program-here",)).run(("click", "1")) is None


@pytest.mark.skipif(not (shutil.which("xdotool") and shutil.which("Xvfb")), reason="needs xdotool and Xvfb")
def test_the_real_one_moves_the_mouse_and_outlives_an_error(monkeypatch):
    display = subprocess.Popen(["Xvfb", "-displayfd", "1", "-noreset", "-screen", "0", "640x480x24"], stdout=subprocess.PIPE,
                               stderr=subprocess.DEVNULL, text=True)
    x = xdo.Xdotool()
    try:
        monkeypatch.setenv("DISPLAY", f":{display.stdout.readline().strip()}")
        assert x.run(("mousemove", "12", "34")) == ""
        assert x.run(("getwindowgeometry", "99999999")) == ""
        assert x.run(("getdisplaygeometry",)) == "640 480"
        assert x.run(("getmouselocation",)).startswith("x:12 y:34 ")
    finally:
        x.close()
        display.kill()
        display.wait()
