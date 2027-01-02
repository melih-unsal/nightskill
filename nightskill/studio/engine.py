"""What the desktop app talks to: one JSON object on each line of stdin, one on each line of stdout.

A question is {"id": 1, "do": "run", ...}, its answer {"id": 1, "ok": true, "data": ...} or {"id": 1, "ok": false, "error": ..., "problem": ...}.
What happens in between comes as {"event": ...}. No port is opened, so nothing else on the computer can give it orders."""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import re
import sys
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from nightskill import web_job as W
from nightskill.studio import flow as F
from nightskill.studio import columns, home, lists, match, practice, repair, runs, schedule, shown

EXPECTED = (ValueError, KeyError, OSError)  # what a person can do something about


class Engine:
    def __init__(self, send: Any) -> None:
        self.send, self.runner = send, runs.Runner(send)
        self.shower: shown.Shower | None = None
        self.shown_since, self.said = 0.0, None

    async def answer(self, question: dict[str, Any]) -> None:
        ident = question.get("id")
        do = getattr(self, "do_" + str(question.get("do")).replace(".", "_"), None)
        try:
            if do is None:
                raise ValueError(f"unknown command {question.get('do')!r}")
            data = do(question)
            self.send({"id": ident, "ok": True, "data": await data if asyncio.iscoroutine(data) else data})
        except Exception as exc:  # noqa: BLE001 - one question never ends the engine
            said = f"{exc.args[0]!r} is missing" if isinstance(exc, KeyError) and exc.args else str(exc) or type(exc).__name__
            self.send({"id": ident, "ok": False, "error": said[:1000], "problem": getattr(exc, "problem", "") or runs.kind_of(exc), "expected": isinstance(exc, EXPECTED)})

    # The copilot of Claude Code, Codex, Gemini CLI, Cursor and OpenClaw (nightskill/copilot.py)

    async def do_copilot(self, q: dict[str, Any]) -> dict[str, Any]:
        """What it saved. With `what`: on, off, or forget with a project and a note."""
        from nightskill import copilot

        if q.get("what") == "on":
            await asyncio.to_thread(copilot.on)
        elif q.get("what"):
            copilot.do(q)
        got = await asyncio.to_thread(copilot.status)
        return {**got, "there": bool(got["agents"])}

    # Flows

    def _job(self, q: dict[str, Any]) -> W.WebJob:
        job = W.load(str(q["flow"]))
        if job is None:
            raise F.FlowError("there is no such flow any more")
        return job

    def do_hello(self, q: dict[str, Any]) -> dict[str, Any]:
        from importlib.metadata import PackageNotFoundError, version

        try:
            number = version("nightskill")
        except PackageNotFoundError:
            number = ""
        return {"version": number, "platform": sys.platform, "folder": str(home.folder().parent)}

    def do_busy(self, q: dict[str, Any]) -> bool:
        """Whether something would be cut off if the app closed now."""
        return bool(self.runner.now or self.shower or self.said)

    def do_flows(self, q: dict[str, Any]) -> list[dict[str, Any]]:
        out, last = [], {}
        for r in runs.history(runs.KEEP):
            last.setdefault(r.get("flow"), r)
        for name in W.names():
            with contextlib.suppress(Exception):  # one broken file does not hide the others
                job, f = W.load(name), None
                f = F.shown(job)
                r = last.get(name)
                out.append({**f, "repair": repair.told(job), "placed": repair.placed(job), "last": {k: r.get(k) for k in ("at", "status", "answer", "rows", "problem") if r.get(k)} if r else None, "changed": _changed(name)})
        return sorted(out, key=lambda f: -f["changed"])

    def do_flow(self, q: dict[str, Any]) -> dict[str, Any]:
        job = self._job(q)
        return {**F.shown(job), "repair": repair.told(job), "placed": repair.placed(job)}

    def do_change(self, q: dict[str, Any]) -> dict[str, Any]:
        job = F.change(self._job(q), q["changes"])
        W.save(job)
        return {**F.shown(job), "repair": repair.told(job), "placed": repair.placed(job)}

    # A step that did not find its button

    def do_repair_look(self, q: dict[str, Any]) -> dict[str, Any]:
        """The picture of the page, and the controls on it."""
        seen = repair.waiting(self._job(q))
        if seen is None:
            raise repair.RepairError("nothing is waiting to be repaired")
        return {**(repair.told(self._job(q)) or {}), **{k: seen[k] for k in ("host", "width", "height", "picture", "given")},
                "controls": [{k: c[k] for k in ("name", "css", "x", "y", "w", "h")} for c in seen["controls"]]}

    async def do_repair_find(self, q: dict[str, Any]) -> dict[str, Any]:
        """An answer that is not where it was, looked for on the kept page by a small model with the person's own key. They say whether it is right."""
        from nightskill.studio import ask

        job = self._job(q)
        seen = repair.waiting(job)
        if seen is None or seen["kind"] != "answer":
            raise repair.RepairError("no answer is looked for")
        value = await ask.answer(job, seen, str(q["key"]), str(q.get("provider") or ""), str(q.get("model") or ""))
        if value and value not in seen.get("not", []) and repair.point(seen, value):
            repair.keep(job.name, seen, seen.get("given"))
        return self.do_repair_look(q)

    def do_repair_put(self, q: dict[str, Any]) -> dict[str, Any]:
        """The person chose the control. `look`: the id of the picture that they saw."""
        job = self._job(q)
        seen = repair.waiting(job)
        if seen is None or seen["id"] != q["look"]:
            raise repair.RepairError("the page was looked at again since then")
        new = repair.repaired(job, seen, int(q["pick"]))
        repair.put(job, new, {**seen, "guess": int(q["pick"])})
        return {**F.shown(new), "repair": None, "placed": repair.placed(new)}

    def do_repair_undo(self, q: dict[str, Any]) -> dict[str, Any]:
        job = repair.undo(self._job(q))
        return {**F.shown(job), "repair": repair.told(job), "placed": repair.placed(job)}

    def do_settings(self, q: dict[str, Any]) -> dict[str, bool]:
        """`change`: {"auto_repair": true}"""
        return repair.settings(**dict(q.get("change") or {}))

    def do_copy(self, q: dict[str, Any]) -> dict[str, Any]:
        from dataclasses import replace

        job = self._job(q)
        title = F.free_title(str(q.get("title") or re.sub(r" \d+$", "", job.title or job.name)))
        job = replace(job, name=F.free_name(title), title=title)
        W.save(job)
        return F.shown(job)

    def do_remove(self, q: dict[str, Any]) -> bool:
        from nightskill import jobs

        self._job(q)
        jobs.path(q["flow"]).unlink()
        schedule.delete(flow=q["flow"])
        repair.gone(q["flow"])
        columns.gone(q["flow"])
        return True

    # Showing it

    async def do_record_start(self, q: dict[str, Any]) -> dict[str, Any]:
        """Opens the window. `signin`: only to sign in at a site, whose session is kept."""
        await self.do_record_cancel(q)
        url = str(q["url"]).strip()
        if url == "practice":
            url = practice.address(q.get("language", "en"))
        practice.wanted(url)
        signin = bool(q.get("signin"))
        self.shower = shown.Shower(url, q.get("language", "en"), headless=bool(os.environ.get("NIGHTSKILL_STUDIO_HEADLESS")), signin=signin,
                                   tell=lambda e: self.send({"event": "record", "status": "event", **e}))
        shower, self.shown_since = self.shower, time.monotonic()
        try:
            await shower.start()
        except Exception:
            await self.do_record_cancel(q)
            raise

        async def wait() -> None:
            await shower.done.wait()
            if self.shower is shower:
                self.send({"event": "record", "status": "closed" if shower.closed else "done", "signin": signin, "url": url})
        asyncio.ensure_future(wait())
        return {"url": url}

    async def do_record_stop(self, q: dict[str, Any]) -> dict[str, Any]:
        """Ends it. Gives the flow that was made, which is saved already, or the site one is signed in at now."""
        shower, self.shower = self.shower, None
        if shower is None:
            raise shown.ShownError("nothing is being shown")
        await shower.stop()
        if shower.signin:
            return {"signed_in": shown.keep_session(shower.url, shower.state)}
        job, login = shown.job_from(shower.events, str(q.get("title") or ""), shower.last_text, shower.sent)
        job.was, job.title = {"seconds": round(time.monotonic() - self.shown_since)}, F.free_title(job.title)
        shown.keep(job, login, shower.state)
        return {"flow": F.shown(job), "login": login.get("how", ""), "notes": login["notes"], "checked": any("(?P<" not in r["pattern"] for r in job.reads)}

    async def do_record_cancel(self, q: dict[str, Any]) -> bool:
        shower, self.shower = self.shower, None
        if shower is not None:
            shower.last_text = "-"
            await shower.stop()
        return shower is not None

    # Saying it, with the person's own key

    async def do_key_check(self, q: dict[str, Any]) -> dict[str, str]:
        from nightskill.studio import ask

        return await ask.check(str(q["key"]), str(q.get("provider") or ""))

    async def do_say(self, q: dict[str, Any]) -> dict[str, Any]:
        from nightskill.studio import ask

        if self.said is not None:
            raise ValueError("another task is being done")
        said = ask.Said(self.send, str(q["key"]), str(q.get("provider") or ""), str(q.get("model") or ""))
        task = asyncio.ensure_future(said.run(str(q["words"])[:8000]))
        self.said = (said, task)
        try:
            out = await task
        except asyncio.CancelledError:
            if not task.cancelled():
                raise
            return {"flow": "", "text": "", "stopped": True}
        finally:
            self.said = None
        return {**out, "flow": F.shown(W.load(out["flow"])) if out["flow"] else None}

    def do_say_reply(self, q: dict[str, Any]) -> bool:
        return self.said is not None and self.said[0].reply(str(q["text"])[:4000])

    def do_say_stop(self, q: dict[str, Any]) -> bool:
        return self.said is not None and self.said[1].cancel()

    # Running it

    async def do_run(self, q: dict[str, Any]) -> dict[str, Any]:
        return await self.runner.once(self._job(q), dict(q.get("given") or {}), str(q.get("by") or "you"), bool(q.get("show")), str(q.get("run") or ""))

    async def do_table_run(self, q: dict[str, Any]) -> dict[str, Any]:
        return await self.runner.table(self._job(q), Path(q["path"]), dict(q.get("columns") or {}), dict(q.get("fixed") or {}), bool(q.get("blanks")), bool(q.get("again")),
                                       bool(q.get("unsure")), str(q.get("by") or "you"), bool(q.get("show")), str(q.get("run") or ""),
                                       limit=int(q.get("limit") or 0), skip=int(q.get("skip") or 0), only=q.get("only"), there=q.get("there"))

    def do_table_look(self, q: dict[str, Any]) -> dict[str, Any]:
        return runs.look(self._job(q), Path(q["path"]))

    def do_match_look(self, q: dict[str, Any]) -> dict[str, Any]:
        """Which row of one list belongs to which of another. Nothing is asked of a model."""
        return lists.look(Path(q["first"]), Path(q["second"]), q.get("used"), str(q.get("kind") or ""), str(q.get("flow") or ""), bool(q.get("again")), self._plan(q))

    def do_match_forget(self, q: dict[str, Any]) -> bool:
        """What a name means was learned from a choice that was wrong, or is not right any more."""
        lists.forget(Path(q["first"]), str(q["name"]), str(q.get("of") or ""))
        return True

    def _plan(self, q: dict[str, Any]) -> dict[str, Any] | None:
        """The schedule that left the rows to a person, when it reads these two lists."""
        return next((e for e in schedule.every() if e["id"] == q.get("schedule") and (at := e.get("lists")) and (at["first"], at["second"]) == (q["first"], q["second"])), None)

    def do_match_make(self, q: dict[str, Any]) -> dict[str, Any]:
        """The table of those that are sure and of those that the person chose."""
        return lists.make(Path(q["first"]), Path(q["second"]), q.get("used"), dict(q.get("chosen") or {}), list(q.get("without") or []), str(q.get("kind") or ""), str(q.get("flow") or ""), bool(q.get("again")), self._plan(q))

    async def do_table_guess(self, q: dict[str, Any]) -> dict[str, str]:
        """The inputs without a column yet, asked of a small model with the person's own key. It sees names, and no row of the table."""
        from nightskill.studio import ask

        job, (names, rows, _) = self._job(q), runs.table_of(Path(q["path"]))
        used, aside = dict(q.get("columns") or {}), match.aside(Path(q["path"]))
        names = [c for c in names if c not in aside]
        return await ask.columns(job, names, columns.kinds(names, rows), used, str(q["key"]), str(q.get("provider") or ""), str(q.get("model") or ""))

    def do_run_stop(self, q: dict[str, Any]) -> bool:
        return self.runner.stop(str(q["run"]))

    def do_history(self, q: dict[str, Any]) -> list[dict[str, Any]]:
        return runs.history(int(q.get("limit") or 200), str(q.get("flow") or ""))

    def do_history_clear(self, q: dict[str, Any]) -> bool:
        runs.clear()
        return True

    # Logins of sites

    def do_logins(self, q: dict[str, Any]) -> list[dict[str, Any]]:
        from nightskill import credentials, sessions

        return ([{"site": c["host"], "how": "password", "user": c["username"], "at": c["saved_at"]} for c in credentials.saved()]
                + [{"site": s["host"], "how": "session", "user": "", "at": s.get("saved_at", 0)} for s in sessions.saved()])

    def do_login_save(self, q: dict[str, Any]) -> bool:
        from nightskill import credentials

        credentials.save(q["site"], q["user"], q["password"])
        return True

    def do_login_remove(self, q: dict[str, Any]) -> bool:
        from nightskill import credentials, sessions

        return sessions.delete(q["site"]) if q.get("how") == "session" else credentials.delete(q["site"])

    # By itself

    def do_schedule(self, q: dict[str, Any]) -> list[dict[str, Any]]:
        return [{**e, **match.waiting(e["flow"])} if e.get("lists") else e for e in schedule.shown()]

    def do_schedule_put(self, q: dict[str, Any]) -> list[dict[str, Any]]:
        """`table`: one that was made of two lists stands for these lists. They are matched again each time."""
        self._job(q)
        made = q.get("lists") or match.origin(Path(q["table"])) if q.get("table") else {}
        schedule.put({**q, "id": q.get("schedule"), "lists": made, "table": made["first"] if made else q.get("table")})  # `id` is the one of the question
        return self.do_schedule(q)

    def do_schedule_remove(self, q: dict[str, Any]) -> list[dict[str, Any]]:
        schedule.delete(str(q["schedule"]))
        return self.do_schedule(q)

    def do_match_leave(self, q: dict[str, Any]) -> list[dict[str, Any]]:
        """A person does not want the rows that wait."""
        match.leave(str(q["flow"]))
        return self.do_schedule(q)

    async def tick(self) -> None:
        for e in schedule.due(datetime.now()):
            job = W.load(e["flow"])
            if job is None:
                schedule.delete(e["id"])
            elif e.get("lists"):
                asyncio.ensure_future(self._by_itself(job, e, self._matched(job, e)))
            elif e.get("table"):
                asyncio.ensure_future(self._by_itself(job, e, self.runner.table(job, Path(e["table"]), dict(e.get("columns") or {}), e["given"], bool(e.get("blanks")), by="schedule")))
            else:
                asyncio.ensure_future(self._by_itself(job, e, self.runner.once(job, e["given"], "schedule")))

    async def _matched(self, job: W.WebJob, e: dict[str, Any]) -> None:
        """Matches the two lists again and enters what is sure and new. The rest waits for a person."""
        columns = dict(e.get("columns") or {})
        made = await asyncio.to_thread(lists.alone, e, job.name)
        fresh = match.wait(job.name, made["wait"], made["held"], made["strange"])
        waits = {"waiting": len(made["wait"]), "fresh": fresh, "late": 0 if fresh else match.late(job.name), "strange": match.waiting(job.name)["strange"]}
        if made["path"]:
            await self.runner.table(job, Path(made["path"]), columns, e["given"], bool(e.get("blanks")), by="schedule", waits=waits)
            return
        entry = {"id": uuid.uuid4().hex[:12], "flow": job.name, "title": F.shown(job)["title"], "at": datetime.now().isoformat(timespec="seconds"), "by": "schedule", "status": "done",
                 "table": e["table"], "rows": {}, "now": 0, **waits}
        runs.note(entry)
        self.send({"event": "table", **entry, "run": entry["id"], "ended": True})

    async def _by_itself(self, job: W.WebJob, e: dict[str, Any], work: Any) -> None:
        """Nobody looks when it runs. What stops it before the first step is in the history too, and the app tells it."""
        try:
            await work
        except EXPECTED as exc:
            entry = {"id": uuid.uuid4().hex[:12], "flow": job.name, "title": F.shown(job)["title"], "at": datetime.now().isoformat(timespec="seconds"), "by": "schedule",
                     "status": "failed", "problem": runs.kind_of(exc), "detail": str(exc)[:1000], **({"table": e["table"]} if e.get("table") else {})}
            runs.note(entry)
            self.send({"event": "table" if e.get("table") else "run", **entry, "run": entry["id"], "ended": True})

    # Giving and getting

    def do_share(self, q: dict[str, Any]) -> dict[str, Any]:
        from nightskill import share

        job, notes = share.ready(self._job(q), bool(q["examples"]) if "examples" in q else None)
        link = share.link(job)
        return {"link": link, "code": link.partition("#")[2], "notes": notes}

    def do_import_look(self, q: dict[str, Any]) -> dict[str, Any]:
        from nightskill import share

        job = share.get(str(q["source"]).strip())
        return {**F.shown(job), "private": [h for h in share.hosts(job) if share.private(h)]}

    def do_import_keep(self, q: dict[str, Any]) -> dict[str, Any]:
        from nightskill import share

        job = share.keep(share.get(str(q["source"]).strip()))
        if (title := F.free_title(job.title or job.description, job.name)) != (job.title or job.description):
            job.title = title
            W.save(job)
        return F.shown(job)

    # Agents

    def do_agents(self, q: dict[str, Any]) -> list[dict[str, Any]]:
        from nightskill.studio import connect

        return connect.found()

    async def do_agent_connect(self, q: dict[str, Any]) -> dict[str, Any]:
        from nightskill.studio import connect

        return await asyncio.to_thread(connect.connect, str(q["agent"]))

    async def do_agent_disconnect(self, q: dict[str, Any]) -> dict[str, Any]:
        from nightskill.studio import connect

        return await asyncio.to_thread(connect.disconnect, str(q["agent"]))

    def do_agent_text(self, q: dict[str, Any]) -> str:
        from nightskill.studio import connect

        return connect.snippet(str(q.get("agent") or ""))

    async def close(self) -> None:
        await self.do_record_cancel({})
        await self.runner.close()


def _changed(name: str) -> float:
    from nightskill import jobs

    return round(jobs.path(name).stat().st_mtime, 3)


def _state() -> list[tuple[str, float]]:
    out = []
    for n in W.names():
        with contextlib.suppress(OSError):
            out.append((n, _changed(n)))
    return out


def pipe() -> Any:
    """What writes one JSON object a line to the other side. A line that some library prints must not be taken for one."""
    out, lock = os.fdopen(os.dup(1), "w", encoding="utf-8", newline="\n"), threading.Lock()
    os.dup2(2, 1)
    sys.stdout = sys.stderr

    def send(what: dict[str, Any]) -> None:
        with lock, contextlib.suppress(OSError):
            out.write(json.dumps(what, ensure_ascii=False, default=str) + "\n")
            out.flush()
    return send


async def lines_of(stream: Any) -> Any:
    """The lines of the other side, until it goes away."""
    loop, inbox = asyncio.get_running_loop(), asyncio.Queue()

    def listen() -> None:
        with contextlib.suppress(RuntimeError):  # the loop is closed already
            for raw in stream:
                loop.call_soon_threadsafe(inbox.put_nowait, raw)
            loop.call_soon_threadsafe(inbox.put_nowait, None)
    threading.Thread(target=listen, daemon=True).start()
    while (raw := await inbox.get()) is not None:
        yield raw


async def serve() -> None:
    from nightskill.studio.agent import live_file

    send = pipe()
    engine = Engine(send)

    async def look_around() -> None:
        """Flows that an agent or a command made, what an agent does right now, and what is due."""
        flows, n, at = await asyncio.to_thread(_state), 0, live_file().stat().st_size if live_file().exists() else 0
        while True:
            await asyncio.sleep(0.5)
            n += 1
            with contextlib.suppress(OSError, ValueError):
                size = live_file().stat().st_size
                if size != at:
                    with live_file().open("rb") as f:
                        f.seek(at if size > at else 0)
                        new = f.read()
                    whole = new[:new.rfind(b"\n") + 1]
                    at = (at if size > at else 0) + len(whole)
                    for line in whole.splitlines():
                        send({"event": "live", **json.loads(line)})
            if n % 4 == 0 and (now := await asyncio.to_thread(_state)) != flows:
                flows = now
                send({"event": "flows"})
            if n % 40 == 0:
                with contextlib.suppress(Exception):
                    await engine.tick()
    around, work = asyncio.ensure_future(look_around()), set()
    send({"event": "ready"})
    async for raw in lines_of(sys.stdin.buffer):
        try:
            question = json.loads(raw)
        except ValueError:
            continue
        if isinstance(question, dict):
            task = asyncio.ensure_future(engine.answer(question))
            work.add(task)
            task.add_done_callback(work.discard)
    around.cancel()
    await engine.close()
