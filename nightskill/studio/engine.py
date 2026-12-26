"""What the desktop app talks to: one JSON object on each line of stdin, one on each line of stdout.

A question is {"id": 1, "do": "run", ...}, its answer {"id": 1, "ok": true, "data": ...} or {"id": 1, "ok": false, "error": ..., "problem": ...}.
What happens in between comes as {"event": ...}. No port is opened, so nothing else on the computer can give it orders."""

from __future__ import annotations

import asyncio
import contextlib
import json
import os
import sys
import threading
import time
from datetime import datetime
from pathlib import Path
from typing import Any

from nightskill import web_job as W
from nightskill.studio import flow as F
from nightskill.studio import home, runs, schedule, shown

EXPECTED = (ValueError, KeyError, OSError)  # what a person can do something about


class Engine:
    def __init__(self, send: Any) -> None:
        self.send, self.runner = send, runs.Runner(send)
        self.shower: shown.Shower | None = None
        self.shown_since, self._live = 0.0, None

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
            self.send({"id": ident, "ok": False, "error": said[:1000], "problem": runs.kind_of(exc), "expected": isinstance(exc, EXPECTED)})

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

    def do_flows(self, q: dict[str, Any]) -> list[dict[str, Any]]:
        out, last = [], {}
        for r in runs.history(runs.KEEP):
            last.setdefault(r.get("flow"), r)
        for name in W.names():
            with contextlib.suppress(Exception):  # one broken file does not hide the others
                job, f = W.load(name), None
                f = F.shown(job)
                r = last.get(name)
                out.append({**f, "last": {k: r.get(k) for k in ("at", "status", "answer", "rows", "problem") if r.get(k)} if r else None, "changed": _changed(name)})
        return sorted(out, key=lambda f: -f["changed"])

    def do_flow(self, q: dict[str, Any]) -> dict[str, Any]:
        return F.shown(self._job(q))

    def do_change(self, q: dict[str, Any]) -> dict[str, Any]:
        job = F.change(self._job(q), q["changes"])
        W.save(job)
        return F.shown(job)

    def do_copy(self, q: dict[str, Any]) -> dict[str, Any]:
        from dataclasses import replace

        job = self._job(q)
        title = str(q.get("title") or f"{job.title or job.name} 2")
        job = replace(job, name=F.free_name(title), title=title)
        W.save(job)
        return F.shown(job)

    def do_remove(self, q: dict[str, Any]) -> bool:
        from nightskill import jobs

        self._job(q)
        jobs.path(q["flow"]).unlink()
        schedule.delete(flow=q["flow"])
        return True

    # Showing it

    async def do_record_start(self, q: dict[str, Any]) -> dict[str, Any]:
        """Opens the window. `signin`: only to sign in at a site, whose session is kept."""
        await self.do_record_cancel(q)
        url = str(q["url"]).strip()
        url = url if "://" in url else f"https://{url}"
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
        job, login = shown.job_from(shower.events, str(q.get("title") or ""), shower.last_text)
        job.was = {"seconds": round(time.monotonic() - self.shown_since)}
        shown.keep(job, login, shower.state)
        return {"flow": F.shown(job), "login": login.get("how", ""), "notes": login["notes"], "checked": any("(?P<" not in r["pattern"] for r in job.reads)}

    async def do_record_cancel(self, q: dict[str, Any]) -> bool:
        shower, self.shower = self.shower, None
        if shower is not None:
            shower.last_text = "-"
            await shower.stop()
        return shower is not None

    # Running it

    async def do_run(self, q: dict[str, Any]) -> dict[str, Any]:
        return await self.runner.once(self._job(q), dict(q.get("given") or {}), str(q.get("by") or "you"), bool(q.get("show")), str(q.get("run") or ""))

    async def do_table_run(self, q: dict[str, Any]) -> dict[str, Any]:
        return await self.runner.table(self._job(q), Path(q["path"]), dict(q.get("columns") or {}), dict(q.get("fixed") or {}), bool(q.get("blanks")), bool(q.get("again")),
                                       bool(q.get("unsure")), str(q.get("by") or "you"), bool(q.get("show")), str(q.get("run") or ""))

    def do_table_look(self, q: dict[str, Any]) -> dict[str, Any]:
        return runs.look(self._job(q), Path(q["path"]))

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
        return schedule.shown()

    def do_schedule_put(self, q: dict[str, Any]) -> list[dict[str, Any]]:
        self._job(q)
        schedule.put(q)
        return schedule.shown()

    def do_schedule_remove(self, q: dict[str, Any]) -> list[dict[str, Any]]:
        schedule.delete(str(q["schedule"]))
        return schedule.shown()

    async def tick(self) -> None:
        for e in schedule.due(datetime.now()):
            job = W.load(e["flow"])
            if job is None:
                schedule.delete(e["id"])
            elif e.get("table"):
                asyncio.ensure_future(self._quietly(self.runner.table(job, Path(e["table"]), {}, e["given"], by="schedule")))
            else:
                asyncio.ensure_future(self._quietly(self.runner.once(job, e["given"], "schedule")))

    async def _quietly(self, work: Any) -> None:
        try:
            await work
        except EXPECTED as exc:
            self.send({"event": "problem", "problem": runs.kind_of(exc), "detail": str(exc)[:300]})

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

        return F.shown(share.keep(share.get(str(q["source"]).strip())))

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


async def serve() -> None:
    out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)  # a line that some library prints must not be taken for an answer
    lock, loop, inbox = threading.Lock(), asyncio.get_running_loop(), asyncio.Queue()

    def send(what: dict[str, Any]) -> None:
        with lock, contextlib.suppress(OSError):
            out.write(json.dumps(what, ensure_ascii=False, default=str) + "\n")
            out.flush()

    def listen() -> None:
        for raw in sys.stdin.buffer:
            loop.call_soon_threadsafe(inbox.put_nowait, raw)
        loop.call_soon_threadsafe(inbox.put_nowait, None)
    threading.Thread(target=listen, daemon=True).start()
    engine = Engine(send)

    async def look_around() -> None:
        """Flows that an agent or a command made, and what is due."""
        flows, n = await asyncio.to_thread(_state), 0
        while True:
            await asyncio.sleep(2)
            n += 1
            if (now := await asyncio.to_thread(_state)) != flows:
                flows = now
                send({"event": "flows"})
            if n % 10 == 0:
                with contextlib.suppress(Exception):
                    await engine.tick()
    around, work = asyncio.ensure_future(look_around()), set()
    send({"event": "ready"})
    while (raw := await inbox.get()) is not None:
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
