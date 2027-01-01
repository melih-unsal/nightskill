"""An example file of the app's own, made before the app is learned.

Most programs open empty: a notebook without a note, a password manager without a database. Their menus then only say
"select a note first", and exploring them teaches nothing. So nightskill does what a person would do with a new program:
it makes a small file with two or three things in it, in the app itself, and saves it. The app then opens with that file
while it is learned and tested (samples.py), always as it was saved. One lesson of `teach` makes it, for about a cent.
The tools you get start the app as always, without the file.
"""

from __future__ import annotations

import asyncio
import contextlib
import os
import re
import shlex
import shutil
import time
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel

from nightskill import samples
from nightskill.log import get_logger

log = get_logger(__name__)
MAX_STEPS = 26
MAX_USD = 0.04
MAX_BYTES = 20_000_000


class Working(BaseModel):
    name: str  # the file's name, with the ending the app gave it
    holds: list[str] = []  # what was typed into it
    in_view: bool = True  # whether that is on the first screen when the app opens with it


def simple_launch(app: dict[str, Any]) -> bool:
    """Whether the command only starts the program: one that opens a file, or runs a script, has its content already."""
    try:
        words = shlex.split(str(app.get("launch") or ""))
    except ValueError:
        return False
    return 0 < len(words) <= 6 and not any(w in ("&&", "||", ";", "|") or w.endswith(";") for w in words) \
        and not any(Path(w).suffix and "/" in w and not os.access(w, os.X_OK) for w in words[1:])


class _Slot:
    """The run's own desktop, lent to the lesson that makes the file."""

    def __init__(self, url: str) -> None:
        from nightskill.runtime import ns_runtime as rt

        self.url, self._was = url, os.environ.get("NIGHTSKILL_SANDBOX_URL")
        os.environ["NIGHTSKILL_SANDBOX_URL"] = url
        rt._moved_to = None
        rt._launched.clear()

    def stop(self) -> None:
        if self._was is None:
            os.environ.pop("NIGHTSKILL_SANDBOX_URL", None)
        else:
            os.environ["NIGHTSKILL_SANDBOX_URL"] = self._was


def saved_file(home: Path, since: float) -> Path | None:
    """The file the lesson saved: in the folder it was given, else the newest one anywhere in the home but the app's settings."""
    folder = home / samples.WORKING

    def files(top: Path) -> list[Path]:
        return [p for p in top.rglob("*") if p.is_file() and not any(q.startswith(".") for q in p.relative_to(home).parts)
                and not p.name.endswith(("~", ".lock", ".bak", ".tmp")) and p.stat().st_mtime >= since - 1
                and 0 < p.stat().st_size <= MAX_BYTES]
    found = (files(folder) if folder.is_dir() else []) or files(home)
    return max(found, key=lambda p: (p.name.startswith(samples.EXAMPLE), p.stat().st_mtime), default=None)


def file_name(ending: str) -> str:
    """Some apps add the ending of their files on their own, and some then no longer know the file by its name."""
    return samples.EXAMPLE + (ending.strip().lower() if re.fullmatch(r"\.[A-Za-z0-9]{1,8}", ending.strip()) else "")


def task_text(document: str, example: str, path: Path) -> str:
    return (f"Make a small example {document} with content, and save it. Create it as a new file if the app starts without one. "
            f"Put in: {example or 'two or three items, each with a name and some text'}. Put it where the file opens, in no group, folder or "
            f"page of its own unless there is no other way, so that it is in view when the file is opened again. Name what you add 'Example one', "
            f"'Example two' and so on; it need not be exact. What has a page or a notes field of its own gets a line of text in it: click "
            f"into it, type 'Example note: a line of text.' and see that it is there, not only the name. If a password is asked for, use {samples.PASSWORD} each time, and accept the suggested "
            f"settings. Put the content in first and save it last (some apps refuse to save an empty one), with the full path {path} (keep the ending the app adds), and do not close it. "
            "It is done when the content is there and the file with it is on the disk: that is said after the action that saved "
            "it. An app that saves on its own needs no other save.")


NAME_RX = re.compile(r"\s*_?(file ?name|name|location)\s*:?\s*$", re.I)
MAKES_RX = re.compile(r"\b(?:create|new|add|insert|save)\b", re.I)


def how_lines(targets: list[Any], most: int = 10) -> str:
    """What the research found about creating, adding and saving in this app: the tasks that say how they are done."""
    return "\n".join(f"- {t.name}: {t.how.strip()[:200]}" for t in [t for t in targets if t.how.strip() and MAKES_RX.search(t.name)][:most])


def shows(text: str, holds: list[str], name: str) -> bool:
    low = text.lower()
    return any(h.lower() in low for h in holds) or Path(name).stem.lower() in low


def other_window(first: list[str], now: list[str]) -> bool:
    """Whether the app opens with another main window than without a file ("My accounts - Grisbi", not "Grisbi Application"), and with
    no second one, which would be a message. A number in a title ("Untitled 2") says nothing."""
    def plain(w: str) -> str:
        return re.sub(r"\W*\d+\W*", " ", w).strip("* ").lower()
    return len(now) == 1 and bool(first) and bool(plain(now[0])) and plain(now[0]) not in {plain(w) for w in first}


async def save_as_it_is(driver: Any, path: Path, home: Path, since: float) -> None:
    """Saves what the document holds when the actions are used up. Grisbi had its account and refused the first transaction: the
    half empty file opens the 27 entries of the menus that are grey without one."""
    from nightskill.drivers.base import Action

    await driver.act(Action(kind="key", keys="Escape"))
    before = (await driver.snapshot()).windows
    await driver.act(Action(kind="key", keys="ctrl+s"))
    for n in range(10):
        await asyncio.sleep(0.5)
        if saved_file(home, since):
            return
        if n not in (2, 6):
            continue
        snap = await driver.snapshot()
        mine = [e for e in snap.elements if e.window == snap.window_title and snap.window_title not in before]
        name = next((e for e in mine if e.role == "text" and NAME_RX.match(e.name or "")), None)
        yes = next((e for e in mine if e.role == "push button" and re.fullmatch(r"_?(save|yes|ok)", e.name or "", re.I)), None)
        if name:
            await driver.act(Action(kind="type", element_id=name.id, text=str(path), clear=True))
            await driver.act(Action(kind="key", keys="Return"))
        elif yes:  # "Save changes in 'example.gsb' file?"
            await driver.act(Action(kind="click", element_id=yes.id))


async def make(app: dict[str, Any], document: str, example: str, api_url: str, home: Path, ask: Any, *, how: str = "", ending: str = "",
               say: Callable[[str], None] = lambda _m: None) -> Working | None:
    """Makes the file on the desktop at `api_url`, whose home folder is `home`, and keeps it for the runs of this app.
    None when the app would not save one, or does not show it when it is opened with it: then it is learned as it opens."""
    from nightskill.drivers.remote import RemoteDriver
    from nightskill.teach import Lesson, show

    folder = home / samples.WORKING
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir(parents=True)
    lesson = Lesson(dict(app), task_text(document, example, folder / file_name(ending)), home)
    lesson.dummy = samples.PASSWORD
    started, told = time.time(), [""]
    first: list[str] = []

    def news() -> str:
        """Whether the file is on the disk (a save dialog that stays open for a moment looks like one that failed), and when it
        is time to save what is there: a name that will not change is no reason to end without a file."""
        path = saved_file(home, started)
        state = f"{path.name}, {path.stat().st_size} bytes" if path else ""
        if not path and len(lesson.shown) in (MAX_STEPS - 10, MAX_STEPS - 5):
            return "few actions are left: save the file now, with what it holds"
        if state == told[0]:
            return ""
        told[0] = state
        return f"on the disk now: {state}"

    try:
        try:
            await asyncio.to_thread(lesson.start, _Slot(api_url))
            first = (await RemoteDriver(api_url).snapshot()).windows
            await show(lesson, ask, say, max_steps=MAX_STEPS, how=how, news=news)
        except Exception as exc:  # noqa: BLE001 - a lesson that ended early may have saved the file all the same
            if saved_file(home, started) is None:
                say(f"{str(exc)[:160]}")
                if lesson.shown:
                    with contextlib.suppress(Exception):
                        await save_as_it_is(RemoteDriver(api_url), folder / file_name(ending), home, started)
        path = saved_file(home, started)
        if path is None:
            return None
        typed = [s.text for s in lesson.shown if s.op == "type" and s.text]
        made = Working(name=path.name, holds=[t for t in dict.fromkeys(typed)
                                              if samples.PASSWORD not in t and "/" not in t and 3 < len(t) < 200][:12])
        keep = samples.keep_working(app["name"], path, password=any(s.text == samples.PASSWORD and "password" in (s.role or "")
                                                                             for s in lesson.shown))
    finally:
        await asyncio.to_thread(lesson.close)
    driver = RemoteDriver(api_url)
    try:
        await driver.launch(app)
        for _ in range(8):  # a file with much in it is there a moment after the window
            snap = await driver.snapshot()
            text = "\n".join([*snap.windows, *snap.texts, *(f"{e.name} {e.value or ''}" for e in snap.elements)])
            if shows(text, made.holds, made.name) or other_window(first, snap.windows):
                made.in_view = any(h.lower() in text.lower() for h in made.holds)
                say(f"the app opens with {made.name} from now on")
                return made
            await asyncio.sleep(0.5)
        say("the app does not show the example file it was opened with")
    except Exception as exc:  # noqa: BLE001
        say(f"the app did not open with the example file: {str(exc)[:160]}")
    finally:
        await driver.close()
    shutil.rmtree(keep.parent, ignore_errors=True)
    return None


def note(w: Working) -> str:
    """What the planner and the explorers are told instead of "first create a document"."""
    inside = "; ".join(repr(h[:40]) for h in w.holds[:6])
    away = "" if w.in_view or not w.holds else " It is not on the first screen: open the group, folder or page it is in first."
    return (f"The app opens with an example file, {w.name}" + (f", that holds {inside}" if inside else "")
            + "." + away + " It is a scratch copy, as new at every start: work in it, change it and delete from it freely.")
