"""Runs a flow for the app: with its cards lighting up, over a table, and with a history of what came of it. No model is asked."""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
import threading
import time
import uuid
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

from nightskill import reopen
from nightskill import table_run as T
from nightskill import web_job as W
from nightskill.browsers import NoBrowser
from nightskill.studio import columns as C
from nightskill.studio import flow as F
from nightskill.studio import home, practice, repair
from nightskill.studio import match as M

KEEP = 2000  # runs in the history
IDLE_S = 60  # so long the hidden browser stays for the next run
Tell = Callable[[dict[str, Any]], None]


WHAT = re.compile(r'the (?:page does not show|site says) ("(?:[^"\\]|\\.)*")(?: anywhere, so it|, so the page) does not show what')


def what_of(said: str) -> dict[str, str]:
    """The value that is nowhere on the page, or what the site says instead, for the sentence about it."""
    found = WHAT.search(said)
    return {"what": json.loads(found[1])[:200]} if found else {}


def kind_of(exc: BaseException) -> str:
    """What went wrong, as one word that the app has a sentence and a way out for."""
    if known := getattr(exc, "problem", ""):
        return str(known)
    said = f"{exc} {getattr(exc, 'log', '')}"
    if isinstance(exc, NoBrowser):
        return "browser"
    for kind, sign in (("slow", r"Page\.(goto|reload): Timeout|net::ERR_(CONNECTION_)?TIMED_OUT"), ("busy", r"did not give this page: (429|50[234])"), ("broken", r"did not give this page: 5\d\d"), ("blocked", r"did not give this page: 403"), ("certificate", r"net::ERR_(CERT|SSL)"), ("offline", r"net::ERR_(INTERNET|NAME|ADDRESS|CONNECTION|NETWORK|TIMED|EMPTY|TUNNEL|PROXY)"), ("nologin", r"login of \S+ is not saved"),
                       ("wronglogin", r"login form: the login may have changed"), ("login", r"login form"),
                       ("password", r"would type your (login|password)"), ("differs", r"opened again the (site has something else|record is not there)"), ("refused", r"the site does not say that it was done"), ("another", r"the site says that it was done for "),
                       ("values", r"needs [^=]+=|has no input| is empty\s*$"), ("nothing", r'the site says ".*, so the page does not show what'), ("absent", r'does not show ".*" anywhere, so it does not show what'), ("answer", r"does not show what this job reads"), ("missing", r"nothing to click|did not work")):
        if re.search(sign, said):
            return kind
    return "other"


def _card(job: W.WebJob, exc: W.WebJobError) -> str:
    """The card of what could not be read, or of a login that was not taken. The step after it is not to blame."""
    if kind_of(exc) in ("nologin", "wronglogin"):
        return next((c["id"] for c in F.cards(job) if c["kind"] == "login"), "")
    return next((c["id"] for c in F.cards(job) if c["kind"] in ("read", "check") and c["items"][0]["read"] == exc.read), "") if exc.read >= 0 else ""


def inputs_of(job: W.WebJob, given: dict[str, Any]) -> dict[str, Any]:
    """The values of a run. Nothing falls back on what was typed when the flow was shown: that was about somebody else."""
    if missing := [v.get("label") or n for n, v in job.inputs.items() if n not in given]:
        raise W.WebJobError(f"{job.name} needs " + ", ".join(f"{m}=..." for m in missing))
    out: dict[str, Any] = {}
    for name, value in given.items():
        if job.inputs.get(name, {}).get("list"):  # a list, never the name of a file
            out[name] = [str(x).strip() for x in (value if isinstance(value, list) else re.split(r"[\n,]", str(value))) if str(x).strip()]
            if not out[name]:
                raise W.WebJobError(f"{job.inputs[name].get('label') or name} is empty")
        else:
            out[name] = str(value)
    return out


# The history -----------------------------------------------------------------------------------------------------------


def _file() -> Path:
    return home.folder() / "runs.jsonl"


def history(limit: int = 200, flow: str = "") -> list[dict[str, Any]]:
    """The latest runs, the newest first."""
    return [r for r in reversed(home.lines(_file())) if not flow or r.get("flow") == flow][:limit]


def note(entry: dict[str, Any]) -> None:
    import json

    home.add_line(_file(), entry)
    if len(all_runs := home.lines(_file())) > KEEP + 200:
        home.write(_file(), "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in all_runs[-KEEP:]))


def clear() -> None:
    _file().unlink(missing_ok=True)


# Running ---------------------------------------------------------------------------------------------------------------

OURS = ("nightskill_status", "nightskill_detail", "nightskill_result")  # what a result file has more than its table
SHOWN = 20  # so many rows that differ are told one by one


class Runner:
    """One hidden browser for the runs one after the other. A run that is watched has a window of its own."""

    def __init__(self, tell: Tell = lambda e: None) -> None:
        self.tell, self._browser, self._users, self._ends = tell, None, 0, None
        self.now: dict[str, asyncio.Task[Any] | threading.Event] = {}
        self._matched: dict[str, asyncio.Lock] = {}

    async def _hidden(self) -> W.Browser:
        if self._ends:
            self._ends.cancel()
        self._browser = self._browser or W.Browser()
        return self._browser

    def _rest(self) -> None:
        async def end() -> None:
            await asyncio.sleep(IDLE_S)
            await self.close()
        if not self._users:
            self._ends = asyncio.ensure_future(end())

    async def close(self) -> None:
        browser, self._browser = self._browser, None
        if browser is not None:
            await browser.close()

    def stop(self, run: str) -> bool:
        at = self.now.get(run)
        if isinstance(at, threading.Event):
            at.set()
        elif at is not None:
            at.cancel()
        return at is not None

    async def once(self, job: W.WebJob, given: dict[str, Any], by: str = "you", show: bool = False, run: str = "") -> dict[str, Any]:
        """Runs it, tells about each card, and gives the entry for the history. It never raises for what a site does."""
        run = run or uuid.uuid4().hex[:12]
        began, where, last = time.monotonic(), [""] * len(job.steps), [""]
        entry: dict[str, Any] = {"id": run, "flow": job.name, "title": F.shown(job)["title"], "at": datetime.now().isoformat(timespec="seconds"), "by": by, "status": "done"}

        def step(n: int, line: str) -> None:
            card = where[n] if n < len(where) else ""
            if card != last[0]:
                last[0] = card
                self.tell({"event": "run", "run": run, "flow": job.name, "card": card, "status": "running"})

        practice.wanted(job.steps[0] if job.steps else "")
        eye, seen = repair.Eye(job, {}), {}

        async def go() -> str:
            given_now = eye.given = inputs_of(job, given)
            where[:] = F.card_of(job, given_now)
            browser = W.Browser(headless=False) if show else await self._hidden()
            self._users += not show
            try:
                return await W.run(repair.copy(job), given_now, browser, step, helper=eye, reopened=seen)
            finally:
                self._users -= not show
                if show:
                    await browser.close()
                else:
                    self._rest()
        self.tell({"event": "run", "run": run, "flow": job.name, "card": "", "status": "started", "by": by})
        task = self.now[run] = asyncio.ensure_future(go())
        try:
            entry["answer"] = (await task)[:20000]
            repair.forget(job.name)
            if done := eye.end():
                entry["repaired"] = done
        except W.WebJobError as exc:
            entry |= {"status": W.row_failed(job, exc) if hasattr(exc, "at") else "failed", "problem": kind_of(exc), "detail": str(exc)[:1000], "card": _card(job, exc) or last[0], **what_of(str(exc))}
            if eye.seen:
                repair.keep(job.name, eye.seen, eye.given)
        except asyncio.CancelledError:
            if not task.cancelled():
                raise
            entry |= {"status": "stopped", "card": last[0], **({"sent": True} if eye.went else {})}
        except Exception as exc:  # noqa: BLE001 - no browser, or it was closed: the person hears it, the engine goes on
            entry |= {"status": "unsure" if eye.went else "failed", "problem": kind_of(exc), "detail": str(exc).splitlines()[0][:1000], "card": last[0]}
        finally:
            self.now.pop(run, None)
        if seen:
            entry["reopened"] = {k: seen[k] for k in ("same", "wrong", "unseen")}
        entry["seconds"] = round(time.monotonic() - began, 1)
        note({**entry, "given": {k: v for k, v in given.items() if k in job.inputs}})
        self.tell({"event": "run", **entry, "run": run, "status": entry["status"], "ended": True, "repair": bool(eye.seen)})
        return entry

    async def table(self, job: W.WebJob, path: Path, *how: Any, **more: Any) -> dict[str, Any]:
        """Tables that were made of the same two lists can have the same rows: one flow does them one after the other, and the second leaves out what the first did."""
        if not M.origin(path):
            return await self._table(job, path, *how, **more)
        async with self._matched.setdefault(job.name, asyncio.Lock()):
            return await self._table(job, path, *how, **more)

    async def _table(self, job: W.WebJob, path: Path, columns: dict[str, str], fixed: dict[str, str], blanks: bool = False, again: bool = False,
                     unsure: bool = False, by: str = "you", show: bool = False, run: str = "", limit: int = 0, skip: int = 0,
                     only: list[int] | None = None, there: list[int] | None = None, waits: dict[str, int] | None = None) -> dict[str, Any]:
        """Once for each row. `columns`: {input: column}. A row that is done stays done when the table runs again, unless `again`.
        `skip`: so many rows at the top were done before in another way. For the rows that nobody was sure about, after a person looked at
        the site: those of `there` are done, and of the table only those of `only` run."""
        run = run or uuid.uuid4().hex[:12]
        names, rows, ready, journal = plan(job, path, columns, fixed, blanks)
        if by == "you" and columns:
            C.remember(job, columns)
        if again:
            for file in journal.path, journal.lock:
                file.unlink(missing_ok=True)
            journal.last = {}
        loop, stop, began = asyncio.get_running_loop(), threading.Event(), time.monotonic()
        entry: dict[str, Any] = {"id": run, "flow": job.name, "title": F.shown(job)["title"], "at": datetime.now().isoformat(timespec="seconds"), "by": by,
                                 "table": str(path), "status": "done", **(waits or {})}
        practice.wanted(job.steps[0] if job.steps else "")
        browser = W.Browser(headless=not show, one_window=True)
        if job.acts:
            M.watch(path, rows, journal, job.name, columns)
        went = [] if again or not job.acts else M.elsewhere(path, job.name)
        _before(ready, [n < skip or was and not again or n < len(went) and went[n] for n, was in enumerate(table_of(path)[2])], journal)
        if there:
            with journal:
                for r in ready:
                    if r.line in there and journal.status(r) == "unsure":
                        journal.note(r, "done", "it was on the site")
        left = T.todo(ready, journal, unsure, limit) if only is None else [r for r in T.todo(ready, journal, True) if r.line in only]
        broken, now, mended, compared = [None], [job], [], {"same": 0, "unseen": 0, "wrong": 0, "fields": {}, "rows": []}  # the page of a step that did not work, the flow as repaired by now, and what was repaired

        class InHere:
            """A row runs in the engine's own browser, so the app needs no Python next to it."""
            alive = True

            def __init__(self, _: Any) -> None:
                pass

            def run(self, params: dict[str, Any]) -> dict[str, str]:
                values = {n: params.get(n, "") for n in job.inputs}
                eye, mine, seen = repair.Eye(now[0], {}), repair.copy(now[0]), {}
                try:
                    eye.given = inputs_of(job, values)
                    done = asyncio.run_coroutine_threadsafe(W.run(mine, eye.given, browser, helper=eye, reopened=seen), loop)
                    result = done.result(T.ROW_S)
                    broken[0] = None
                    mended.extend(eye.end())
                    now[0] = eye.job
                    return {"status": "done", "result": result, "detail": reopen.line(seen)}
                except W.WebJobError as exc:
                    broken[0] = eye.seen or broken[0]
                    if kind_of(exc) in ("nologin", "wronglogin", "login") and not exc.sent:  # the next rows would end the same way, and a site locks an account after a few tries
                        return {"status": "stop", "detail": str(exc)}
                    return {"status": W.row_failed(job, exc) if hasattr(exc, "at") else "failed", "detail": str(exc)}
                except TimeoutError:
                    done.cancel()
                    return {"status": "unsure", "detail": f"it took longer than {T.ROW_S:.0f} seconds and was stopped"}
                except Exception as exc:  # noqa: BLE001 - no browser: the next rows would end the same way
                    return {"status": "unsure" if eye.went else "stop", "detail": str(exc).splitlines()[0]}
                finally:
                    now[0] = replace(now[0], reopen=mine.reopen)
                    if seen:
                        compared["wrong" if seen["wrong"] else "same" if seen["same"] else "unseen"] += 1
                        compared["fields"] |= {w["key"]: w["label"] for w in seen["wrong"]}
                        if seen["wrong"] and len(compared["rows"]) < SHOWN:
                            compared["rows"].append({"row": 0, "name": next((v for v in values.values() if v), "")[:120], "wrong": seen["wrong"]})

            def close(self) -> None:
                pass

        def said(row: T.Row, what: dict[str, str]) -> None:
            if compared["rows"] and not compared["rows"][-1]["row"]:
                compared["rows"][-1]["row"] = row.line
            loop.call_soon_threadsafe(self.tell, {"event": "table", "run": run, "flow": job.name, "row": row.line, "status": what["status"], "detail": what.get("detail", "")[:300],
                                                  "answer": what.get("result", "")[:300], "at": left.index(row) + 1, "of": len(left)})
        self.now[run] = stop
        self.tell({"event": "table", "run": run, "flow": job.name, "status": "started", "of": len(left), "rows": len(ready), "by": by})
        try:
            with journal:
                report = await asyncio.to_thread(T.run_rows, T_tool(job, blanks), left, journal, said, stop, 0.0, InHere)
            if broken[0]:
                repair.keep(job.name, broken[0], None)
            elif report.now["done"]:
                repair.forget(job.name)
            if mended:
                entry["repaired"] = mended
            result = _write(_result(path, job), names, rows, ready, journal, bool(job.reads and job.answer))
            counts: dict[str, int] = {}
            missed: list[dict[str, Any]] = []
            for r, status, detail, _ in T.outcome(ready, journal):
                counts[status] = counts.get(status, 0) + 1
                if status != "done" and detail and len(missed) < SHOWN:
                    missed.append({"row": r.line, "name": next((v for v in rows[r.line - 1].values() if v), "")[:120], "detail": detail[:300], **({"unsure": True} if status == "unsure" else {}),
                                   **({"empty": r.problem.removesuffix(" is empty")} if r.problem.endswith(" is empty") else {"problem": kind_of(W.WebJobError(detail)), **what_of(detail)})})
            entry |= {"rows": counts, "now": report.ran, "result": str(result)}
            M.same(path, result)
            if missed:
                entry["missed"] = missed
            if any(compared.values()):  # rows that differ are in the result file, the first of them also here
                entry["reopened"] = compared
            if report.stopped:
                entry |= {"status": "stopped", "detail": "" if report.stopped == "stopped by you" else report.stopped}
                if entry["detail"]:
                    entry |= {"status": "failed", "problem": kind_of(W.WebJobError(report.stopped))}
            elif counts.get("done", 0) < len(ready):
                entry["status"] = "partly"
        finally:
            self.now.pop(run, None)
            await browser.close()
        entry["seconds"] = round(time.monotonic() - began, 1)
        note(entry)
        self.tell({"event": "table", **entry, "run": run, "status": entry["status"], "ended": True, "repair": bool(broken[0])})
        return entry


def T_tool(job: W.WebJob, blanks: bool) -> Any:
    tool, boxes = W.as_tool(job), F.boxes(job)
    for p in tool.spec["params"]:
        p["optional"] = blanks or p["name"] in boxes  # an empty cell is a box without a tick
    return tool


def table_of(path: Path) -> tuple[list[str], list[dict[str, str]], list[bool]]:
    """(its columns, its rows, which of them are done). A result file can be given again, with what was missing filled in: what we wrote into it is no column,
    and what it calls done is not done twice."""
    names, rows = T.read_table(path, guess=True)
    return [c for c in names if c not in OURS], rows, [r.get("nightskill_status") == "done" for r in rows]


def _before(ready: list[T.Row], early: list[bool], journal: T.Journal) -> None:
    """Notes the rows that were done before in another way, so that they are not run again."""
    if mine := [r for r, is_done in zip(ready, early) if is_done and not r.problem and journal.status(r) != "done"]:
        with journal:
            for r in mine:
                journal.note(r, "done", "it was there already")


def plan(job: W.WebJob, path: Path, columns: dict[str, str], fixed: dict[str, str], blanks: bool = False) -> tuple[list[str], list[dict[str, str]], list[T.Row], T.Journal]:
    """What a table would do: (its columns, its rows, the runs they make, what is done of them already)."""
    names, rows, _ = table_of(path)
    tool = T_tool(job, blanks)
    used = dict(columns) or {n: c for n, c in C.known(job, names, M.aside(path)).items() if n not in fixed}
    if wrong := [c for n, c in used.items() if not C.parts(c, names) or n not in job.inputs]:
        raise T.TableError(f"the table has no column {', '.join(wrong)}", "columns")
    if missing := [v.get("label") or n for n, v in job.inputs.items() if n not in used and n not in fixed and not blanks]:
        raise T.TableError(f"no column for {', '.join(missing)}", "columns")
    ready = T.prepare(tool, C.joined(rows, used.values(), names), used, {n: v for n, v in fixed.items() if n in job.inputs and n not in used})
    folder = home.folder() / "tables" / hashlib.sha256(str(path.resolve()).encode()).hexdigest()[:16]
    folder.mkdir(parents=True, exist_ok=True)
    return names, rows, ready, T.Journal(folder / path.name, job.name)


def look(job: W.WebJob, path: Path) -> dict[str, Any]:
    """A table for the app: its columns, a few rows, which input takes which column (`guess`: to be looked at by a person), and how many rows are done already."""
    names, rows, early = table_of(path)
    aside = M.aside(path)
    whole = C.whole_names(job, [c for c in names if c not in aside])
    match = {n: c for n, c in C.known(job, names, aside).items() if n not in whole}
    left = [c for c in names if not any(c in C.parts(w, names) for w in whole.values())]
    guess = {**C.guess(job, [c for c in left if c not in aside], rows, {**match, **whole}), **whole}
    if aside:  # an email that only the list of people has
        there = set(C.kinds([c for c in names if c not in aside], rows).values())
        guess |= {n: c for n, c in C.guess(job, [c for c in left if c in aside], rows, {**match, **guess}).items() if n not in guess and C.kind(str(job.inputs[n].get("example") or "")) not in {"", "text", *there}}
    done = 0
    try:
        _, _, ready, journal = plan(job, path, {**guess, **match}, {})
        done = sum(journal.status(r) == "done" or was for r, was in zip(ready, early))
    except T.TableError:
        pass
    lists = [Path(made[w]).name for w in ("first", "second")] if (made := M.origin(path)) else []
    return {"path": str(path), "name": path.name, "lists": lists, "columns": names, "joined": C.pairs(names), "rows": rows[:5], "count": len(rows), "match": match, "guess": guess, "done": done,
            "empty": {c: n for c in names if (n := sum(not r[c] for r in rows))}}


def _write(result: Path, *what: Any) -> Path:
    """Where it was written: Excel holds a file that is open there, and what became of the rows must not be lost for that."""
    for n in range(2, 12):
        try:
            T.write_result(result, *what)
            return result
        except PermissionError:
            result = result.with_name(f"{re.sub(r' \(\d+\)$', '', result.stem)} ({n}).csv")
    T.write_result(result, *what)
    return result


def _result(path: Path, job: W.WebJob) -> Path:
    """Next to the table, else in the folder of Studio: the table may be on a stick that is read-only."""
    import os

    end = f" - {F.slug(job.title or job.name)}"
    name = f"{path.stem.removesuffix(end)}{end}.csv"
    if os.access(path.parent, os.W_OK):
        return path.with_name(name)
    folder = home.folder() / "results"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / name
