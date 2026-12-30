"""Teach by demonstration: record what you do in a web app once, and it becomes a tool and a skill.

    nightskill record http://localhost:3000 --name add-contact --describe "Add a contact to the CRM"
    nightskill record crm --name close-ticket --describe "Close a ticket with a note"
    nightskill describe crm --name weekly-report "Every Friday: list the open tickets, then ..."

`record` opens a browser window at the app. Do the task once, then close the window (or press Enter in the
terminal). Every click, typed text, choice and Enter is turned into the steps of one tool: the text you typed
becomes the tool's arguments ("Buy milk" -> `title`), and a button named after it ("Delete Buy milk") follows the
argument. The tool joins the app's MCP server and skills, like a learned one.

`describe` needs no browser: it writes a skill from your words, for the agent to follow with the app's tools.
Both keep what they made in outputs/APP/recordings/, so a later run of `nightskill learn` keeps them.
"""

from __future__ import annotations

import asyncio
import json
import re
import time
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

# Runs in every page of the recording: names each control the way the accessibility tree does, and reports clicks,
# typed text, choices and Enter to the recorder.
RECORDER_JS = r"""(() => {
  if (window.__nsRecorder) return; window.__nsRecorder = true;
  const TEXT = ['text', 'email', 'search', 'password', 'number', 'tel', 'url', ''];
  const isText = el => (el.tagName === 'INPUT' && TEXT.includes((el.getAttribute('type') || '').toLowerCase()))
                       || el.tagName === 'TEXTAREA' || el.isContentEditable;
  const clean = s => (s || '').replace(/\s+/g, ' ').trim().slice(0, 120);
  const role = el => {
    const r = el.getAttribute('role'); if (r) return r;
    const t = (el.getAttribute('type') || '').toLowerCase();
    if (el.tagName === 'A') return 'link';
    if (el.tagName === 'BUTTON' || (el.tagName === 'INPUT' && ['button', 'submit', 'reset', 'image'].includes(t))) return 'button';
    if (el.tagName === 'INPUT' && t === 'checkbox') return 'checkbox';
    if (el.tagName === 'INPUT' && t === 'radio') return 'radio';
    if (el.tagName === 'SELECT') return 'combobox';
    if (isText(el)) return 'textbox';
    return el.tagName.toLowerCase();
  };
  const name = el => {
    const by = el.getAttribute('aria-labelledby');
    if (by) return clean(by.split(/\s+/).map(id => (document.getElementById(id) || {}).innerText || '').join(' '));
    if (el.getAttribute('aria-label')) return clean(el.getAttribute('aria-label'));
    if (el.id) { const l = document.querySelector(`label[for="${CSS.escape(el.id)}"]`); if (l) return clean(l.innerText); }
    const wrap = el.closest('label'); if (wrap && wrap !== el) return clean(wrap.innerText);
    if (isText(el) || el.tagName === 'SELECT') return clean(el.getAttribute('title') || el.getAttribute('placeholder') || el.getAttribute('name'));
    return clean(el.innerText || el.value || el.getAttribute('title') || el.getAttribute('alt') ||
                 (el.querySelector('img[alt]') || {}).alt);
  };
  const css = el => {
    const tid = el.getAttribute('data-testid') || el.getAttribute('data-test');
    if (tid) return `[data-testid="${tid}"]`;
    if (el.id && !/\d{3,}|[:]/.test(el.id) && document.querySelectorAll('#' + CSS.escape(el.id)).length === 1) return '#' + el.id;
    if (el.getAttribute('name') && (isText(el) || el.tagName === 'SELECT')) return `${el.tagName.toLowerCase()}[name="${el.getAttribute('name')}"]`;
    return null;
  };
  const send = ev => { try { window.__nsRecord(ev); } catch (e) {} };
  const describe = el => ({role: role(el), name: name(el), css: css(el)});
  const typed = new WeakMap();
  let lastEnter = 0, lastFocus = null;
  const flush = el => {
    if (!isText(el)) return;
    const value = el.isContentEditable ? el.innerText : el.value;
    if (typed.get(el) === value) return;
    typed.set(el, value);
    send({op: 'type', value, ...describe(el)});
  };
  document.addEventListener('click', e => {
    const el = e.target.closest('a, button, input, select, textarea, label, [role=button], [role=link], [role=tab], ' +
                                '[role=menuitem], [role=checkbox], [role=option], [role=switch], summary');
    if (!el || isText(el) || el.tagName === 'SELECT' || !e.isTrusted) return;
    if (el.tagName === 'LABEL') return;  // the click reaches the field it labels too
    // Enter in a form clicks its submit button for it (no mouse: detail 0): the Enter is already recorded
    if (e.detail === 0 && Date.now() - lastEnter < 300) return;
    const active = document.activeElement; if (active && active !== el) flush(active);
    send({op: 'click', ...describe(el)});
  }, true);
  // focus moving on means the field before it is done: its text comes first
  document.addEventListener('focusin', e => {
    if (lastFocus && lastFocus !== e.target) flush(lastFocus);
    lastFocus = e.target;
  }, true);
  document.addEventListener('change', e => {
    const el = e.target;
    const active = document.activeElement; if (active && active !== el) flush(active);
    if (el.tagName === 'SELECT') send({op: 'select', value: clean((el.selectedOptions[0] || {}).text), ...describe(el)});
    else flush(el);
  }, true);
  document.addEventListener('keydown', e => {
    if (e.key === 'Enter' && e.isTrusted && !e.shiftKey) {
      flush(e.target); lastEnter = Date.now(); send({op: 'key', keys: 'Return'});
    }
  }, true);
  const badge = () => {
    if (!document.body || document.getElementById('__ns_badge')) return;
    const b = document.createElement('div'); b.id = '__ns_badge';
    b.textContent = 'nightskill is recording: do the task, then close this window';
    b.style.cssText = 'position:fixed;right:8px;bottom:8px;z-index:2147483647;background:#111;color:#fff;' +
                      'font:12px sans-serif;padding:6px 10px;border-radius:6px;opacity:.85;pointer-events:none';
    document.body.appendChild(b);
  };
  document.readyState === 'loading' ? document.addEventListener('DOMContentLoaded', badge) : badge();
})();"""


class RecordError(ValueError):
    pass


class Recorder:
    """A browser window that records what the user does. `page` is the Playwright page (tests drive it)."""

    def __init__(self, url: str, headless: bool = False) -> None:
        self.url, self.headless = url, headless
        self.events: list[dict[str, Any]] = []
        self.closed = asyncio.Event()
        self._pw = self._browser = self.page = None

    async def start(self) -> None:
        from playwright.async_api import async_playwright

        from nightskill.agents.webforms import private
        from nightskill.drivers.browser import QUIET_ARGS

        # You may type a password here, so a wrong certificate is taken only from a computer of your own network.
        self._pw = await async_playwright().start()
        self._browser = await self._pw.chromium.launch(headless=self.headless, channel="chromium", args=QUIET_ARGS)
        ctx = await self._browser.new_context(viewport=None if not self.headless else {"width": 1280, "height": 800},
                                              ignore_https_errors=private(self.url))
        await ctx.expose_binding("__nsRecord", lambda source, ev: self.events.append(ev))
        await ctx.add_init_script(RECORDER_JS)
        self.page = await ctx.new_page()
        self.page.on("close", lambda _: self.closed.set())
        self._browser.on("disconnected", lambda _: self.closed.set())
        await self.page.goto(self.url, wait_until="load")

    async def stop(self) -> list[dict[str, Any]]:
        if self.page is not None and not self.page.is_closed():
            # a field still being typed in when the user stops counts
            try:
                await self.page.evaluate("() => document.activeElement && document.activeElement.blur()")
                await self.page.wait_for_timeout(200)
            except Exception:  # noqa: BLE001
                pass
        if self._browser is not None:
            try:
                await self._browser.close()
            except Exception:  # noqa: BLE001
                pass
        if self._pw is not None:
            await self._pw.stop()
        return self.events


async def record_session(url: str, wait_for_enter: bool = True) -> list[dict[str, Any]]:
    """Opens the window and records until it is closed (or Enter is pressed in the terminal)."""
    rec = Recorder(url)
    await rec.start()
    waits = [asyncio.create_task(rec.closed.wait())]
    enter = EnterKey() if wait_for_enter else None
    if enter is not None:
        waits.append(asyncio.create_task(enter.pressed.wait()))
    try:
        await asyncio.wait(waits, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for w in waits:
            w.cancel()
        if enter is not None:
            enter.close()
    return await rec.stop()


class EnterKey:
    """`pressed` is set when Enter is pressed in the terminal. No thread blocks in input(): Python waits for such a
    thread at exit, so closing the window would leave the program waiting for an Enter. On Linux and macOS the
    event loop watches stdin; on Windows a short polling thread reads the console and stops at close()."""

    def __init__(self) -> None:
        import sys

        self.pressed = asyncio.Event()
        self._loop = asyncio.get_running_loop()
        self._fd: int | None = None
        self._stop = None
        if sys.platform == "win32":
            import threading

            if not sys.stdin or not sys.stdin.isatty():
                return
            self._stop = threading.Event()
            threading.Thread(target=self._poll_console, name="nightskill-record-enter", daemon=True).start()
            return
        try:
            fd = sys.stdin.fileno()
            self._loop.add_reader(fd, self._read, fd)
            self._fd = fd
        except (AttributeError, OSError, ValueError, NotImplementedError):  # no stdin: only the window ends it
            pass

    def _read(self, fd: int) -> None:
        import os

        try:
            data = os.read(fd, 1024)
        except OSError:
            data = b""
        if not data:  # end of input: stop watching, the window still ends the recording
            self.close()
        elif b"\n" in data or b"\r" in data:
            self.pressed.set()

    def _poll_console(self) -> None:  # pragma: no cover - Windows
        import msvcrt
        import time as _time

        while self._stop is not None and not self._stop.is_set():
            if msvcrt.kbhit() and msvcrt.getwch() in "\r\n":
                self._loop.call_soon_threadsafe(self.pressed.set)
                return
            _time.sleep(0.1)

    def close(self) -> None:
        if self._fd is not None:
            try:
                self._loop.remove_reader(self._fd)
            except (OSError, ValueError):
                pass
            self._fd = None
        if self._stop is not None:
            self._stop.set()


# events -> a tool ----------------------------------------------------------------------------------------------


def _snake(text: str) -> str:
    out = re.sub(r"[^a-z0-9]+", "_", (text or "").lower()).strip("_")
    return re.sub(r"^\d+_?", "", out)[:30].strip("_")


def to_steps(events: list[dict[str, Any]]) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, str]]:
    """(steps, params, example arguments) of a tool from recorded events. Typed text becomes an argument named after
    its field; a control named after typed text ("Delete Buy milk") follows the argument ("Delete {title}")."""
    steps: list[dict[str, Any]] = []
    params: list[dict[str, Any]] = []
    values: dict[str, str] = {}
    by_field: dict[tuple[str, str, str], str] = {}
    for ev in events:
        op = ev.get("op")
        role, name, css = ev.get("role") or None, ev.get("name") or None, ev.get("css") or None
        if op == "type":
            value = ev.get("value") or ""
            field = (role or "", name or "", css or "")
            # the same field typed again before anything else: only the last text counts
            if steps and steps[-1]["op"] == "type" and by_field.get(field) == steps[-1]["text"].strip("{}"):
                gone = steps.pop()["text"].strip("{}")
                values.pop(gone, None)
                params[:] = [x for x in params if x["name"] != gone]
                by_field.pop(field, None)
            if not value:
                continue
            p = by_field.get(field)
            if p is None or values.get(p) != value:
                base = _snake(name or (css or "").strip("#[]").split("=")[-1].strip('"')) or "text"
                p, n = base, 2
                while p in values:
                    p, n = f"{base}_{n}", n + 1
                by_field[field] = p
                values[p] = value
                params.append({"name": p, "type": "string",
                               "description": f"What to type into {name or 'the field'} (recorded: {value[:60]})"})
            steps.append({"op": "type", "role": role, "name": name, "css": css, "text": "{" + p + "}", "clear": True})
        elif op in ("click", "select"):
            if not name and not css:
                continue
            step = {"op": op, "role": role, "name": name, "css": css}
            if op == "select":
                step["text"] = ev.get("value") or ""
            if name:
                for p, value in values.items():
                    if len(value) >= 3 and value in name:
                        step["name"] = name.replace(value, "{" + p + "}")
                        step["css"] = None  # the control of one row: its name finds it, not a fixed selector
            steps.append(step)
        elif op == "key":
            steps.append({"op": "key", "keys": ev.get("keys") or "Return"})
    if not steps:
        raise RecordError("nothing was recorded: no click, typed text or choice")
    steps.append({"op": "read", "source": "page"})
    return steps, params, values


def tool_spec(app: str, tag: str, description: str, events: list[dict[str, Any]]) -> Any:
    from nightskill.generation.specs import ArgValue, Param, Step, TestCase, ToolSpec, annotate, simple_description, simple_name

    prefix = re.sub(r"\W", "_", app)
    steps, params, values = to_steps(events)
    spec = ToolSpec(
        name=simple_name(f"{prefix}_{_snake(tag).removeprefix(f'{prefix}_') or 'recorded'}", prefix),
        description=simple_description(description.strip() or f"Does '{tag}' in {app}, as recorded", prefix),
        params=[Param(**p) for p in params],
        steps=[Step(**s) for s in steps],
        returns="what the page shows after the steps",
        tests=[TestCase(args=[ArgValue(name=k, value=v) for k, v in values.items()])],
        confidence=1.0,
    )
    return annotate(spec)


# saving ---------------------------------------------------------------------------------------------------------


def app_name_for(url: str, apps: dict[str, Any] | None = None) -> str:
    """The app a link belongs to: a configured or learned web app at the same address, else a new name from its
    host (http://localhost:3000/x gives localhost-3000)."""
    host = urlparse(url if "://" in url else f"https://{url}").netloc.lower()
    for name, cfg in (apps or {}).items():
        at = str((cfg or {}).get("url") or "")
        if (cfg or {}).get("kind") == "web" and at and urlparse(at if "://" in at else f"https://{at}").netloc.lower() == host:
            return name
    name = re.sub(r"[^a-z0-9]+", "-", host).strip("-")[:24] or "web-app"
    return name if name[0].isalpha() else f"app-{name}"  # 127.0.0.1:8000: its tools are Python functions


def _app(app_dir: Path, name: str, url: str | None) -> dict[str, Any]:
    if (app_dir / "mcp_server" / "server.py").exists():
        from nightskill.export import load

        return load(app_dir)[0]
    from nightskill.config import load_apps_config

    cfg = load_apps_config().get(name) or {}
    return {"name": name, "title": cfg.get("title") or name, "kind": "web", "url": url or cfg.get("url")}


def write_recording(app_dir: Path, tag: str, data: dict[str, Any]) -> Path:
    """Keeps what was shown in the app's recordings folder, in place of an earlier recording of the same tag."""
    rec_dir = app_dir / "recordings"
    rec_dir.mkdir(parents=True, exist_ok=True)
    rec = rec_dir / f"{_snake(tag) or 'recorded'}.json"
    rec.write_text(json.dumps({"tag": tag, "at": time.strftime("%Y-%m-%dT%H:%M:%S"), **data}, indent=2) + "\n")
    return rec


def statuses(app_dir: Path) -> dict[str, str]:
    """The status of the tools that were shown (recorded, verified, untested), by their recordings."""
    out = {}
    for path in sorted((app_dir / "recordings").glob("*.json")):
        try:
            data = json.loads(path.read_text())
        except ValueError:
            continue
        if data.get("tool") and data.get("status") != "failed":
            out[data["tool"]] = data.get("status") or "recorded"
    return out


def add_tool(app_dir: Path, app: dict[str, Any], spec: Any, status: str, run_id: str) -> None:
    """Adds a tool to the app's server and skills, in place of one with the same name."""
    from nightskill.generation.render import render_server, render_skills
    from nightskill.generation.specs import ToolSpec

    specs_file = app_dir / "mcp_server" / "tool_specs.json"
    tools = [ToolSpec(**s) for s in json.loads(specs_file.read_text()).values()] if specs_file.exists() else []
    tools = [t for t in tools if t.name != spec.name] + [spec]
    was = statuses(app_dir)
    known = {t.name: "untested" if t.untested else was.get(t.name, "verified") for t in tools}
    render_server(app, tools, run_id, root=app_dir)
    render_skills(app, tools, {**known, spec.name: status}, run_id, [], root_dir=app_dir)


def save(app_dir: Path, tag: str, description: str, url: str, events: list[dict[str, Any]]) -> tuple[Any, Path]:
    """Adds the recorded tool to the app's server and skills (replacing an earlier recording of the same tag).
    Returns (the tool, the recording file)."""
    spec = tool_spec(app_dir.name, tag, description, events)
    rec = write_recording(app_dir, tag, {"description": description, "url": url, "tool": spec.name, "status": "recorded",
                                         "events": events, "spec": spec.model_dump()})
    add_tool(app_dir, _app(app_dir, app_dir.name, url), spec, "recorded", f"recorded-{_snake(tag)}")
    return spec, rec


def describe(app_dir: Path, tag: str, text: str) -> Path:
    """A skill from words alone: what to do and when, using the app's tools if it has some."""
    text = text.strip()
    if len(text) < 10:
        raise RecordError("describe the task in a sentence or more")
    rec_dir = app_dir / "recordings"
    rec_dir.mkdir(parents=True, exist_ok=True)
    path = rec_dir / f"{_snake(tag) or 'described'}.skill.md"
    path.write_text(json.dumps({"tag": tag, "text": text, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}) + "\n")
    write_described(app_dir)
    return path


def write_described(app_dir: Path, skills_root: Path | None = None) -> list[Path]:
    """Writes the skills of every description of the app into its skills/ folder (render_skills calls it, so a
    new run keeps them)."""
    out = []
    root = skills_root or app_dir / "skills"
    specs_file = app_dir / "mcp_server" / "tool_specs.json"
    tools = json.loads(specs_file.read_text()) if specs_file.exists() else {}
    for path in sorted((app_dir / "recordings").glob("*.skill.md")) if (app_dir / "recordings").is_dir() else []:
        try:
            data = json.loads(path.read_text())
        except ValueError:
            continue
        skill = re.sub(r"[^a-z0-9]+", "-", f"{app_dir.name}-{data['tag']}".lower()).strip("-")[:64]
        first = re.split(r"(?<=[.!?])\s", data["text"], maxsplit=1)[0][:300]
        lines = ["---", f"name: {skill}", f"description: {json.dumps(first)}", "---", "",
                 f"# {data['tag'].replace('-', ' ').title()}", "", data["text"], ""]
        if tools:
            lines += [f"## Tools of {app_dir.name}", "",
                      f"Use the `nightskill-{app_dir.name}` MCP server for each step:", ""]
            lines += [f"- `{n}`: {(t.get('description') or '').split('. ')[0]}" for n, t in tools.items()]
            lines.append("")
        lines += [f"Described by hand with `nightskill describe {app_dir.name}` on {data.get('at', '')[:10]}."]
        d = root / skill
        d.mkdir(parents=True, exist_ok=True)
        (d / "SKILL.md").write_text("\n".join(lines) + "\n")
        out.append(d)
    return out
