"""A step that does not find its button any more: nightskill sees it, says what it is called now, and asks whether to repair it.

When a run stops at a control that is not there, the page is still open. A picture of it is kept on this computer, with the place and the
name of each control on it, and one that is alike is pointed at. The person says yes, or clicks on the right one in the picture. With
`auto_repair` on, the run repairs it by itself and goes on, but only where there is no doubt (`sure`). No model is asked, and nothing is
repaired once something was sent: then the site has to be looked at first (step_help.allowed).

An answer that is somewhere else on the page is asked about in the same way, with the texts of the page in the place of its controls. It is
never repaired without asking: a wrong number looks like a right one. The old place is kept, since other pages still have it there."""

from __future__ import annotations

import base64
import contextlib
import json
import os
import re
import uuid
from collections.abc import AsyncIterator
from dataclasses import replace
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from nightskill import step_help as H
from nightskill import web_job as W
from nightskill.js_steps import parse
from nightskill.studio import flow as F
from nightskill.studio import home, shown
from nightskill.studio import reading as R

TALLEST = 3000  # so much of a long page is in the picture
LONG = 2 * TALLEST
MOST = 250  # controls
TEXTS = 700  # texts of a page
ALIKE, SURE = 0.6, 0.75  # from here on a name is pointed at, and repaired without asking
AHEAD = 0.1  # and so much more alike than the next one
CLOSES = re.compile(r"(close|dismiss|x|\u00d7|no,? thanks|not now|maybe later|later|skip|got it|reject(?: all)?|decline|only necessary|"
                    r"kapat|hay\u0131r,? te\u015fekk\u00fcrler|\u015fimdi de\u011fil|daha sonra|sonra|atla|anlad\u0131m|reddet|t\u00fcm\u00fcn\u00fc reddet)", re.I)

MEANS = {w: said.split()[0] for said in ("add new create ekle yeni olu\u015ftur neu hinzuf\u00fcgen anlegen", "edit change modify d\u00fczenle de\u011fi\u015ftir bearbeiten", "delete remove sil kald\u0131r l\u00f6schen entfernen",
                                         "search find ara bul suchen", "save store kaydet speichern") for w in said.split()}  # one word for another, when all the others are the same


# Each text that is seen on the page, with its place. Long ones are no answer.
TEXT = """([most, tallest]) => {
  const out = [], walk = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (out.length < most && walk.nextNode()) {
    const node = walk.currentNode, name = node.data.replace(/\\s+/g, ' ').trim(), at = node.parentElement;
    if (!name || name.length > 120 || !/[\\p{L}\\p{N}]/u.test(name) || !at.checkVisibility({ checkOpacity: true, checkVisibilityCSS: true })) continue;
    const range = document.createRange();
    range.selectNodeContents(node);
    const r = range.getBoundingClientRect(), y = r.y + window.scrollY, x = r.x + window.scrollX;
    if (r.width < 3 || r.height < 6 || y < 0 || x < 0 || y > tallest || x > document.documentElement.clientWidth) continue;
    out.push({ name, css: '', x, y, w: r.width, h: r.height });
  }
  return out;
}"""


class RepairError(ValueError):
    """It cannot be repaired this way; the text says why. `problem`: the same in one word, for the app."""

    def __init__(self, said: str, problem: str = "") -> None:
        super().__init__(said)
        self.problem = problem


class Eye:
    """Looks at the page where a step did not work, in the place of a model (web_job.run takes it as its helper)."""

    left = 0
    kept = False
    went: Any = None  # what the run has sent (sent.Went)

    def __init__(self, job: W.WebJob, given: dict[str, Any]) -> None:
        self.first, self.job, self.given, self.found = copy(job), copy(job), given, []
        self.seen: dict[str, Any] | None = None  # what stopped the run
        self.did: list[dict[str, Any]] = []  # what was repaired in it: {"was", "now", "front"}
        self.at: dict[str, Any] = {}  # the page of the last repair, to be asked about after all

    async def __call__(self, page: Any, job: W.WebJob, n: int, values: dict[str, str], exc: W.WebJobError) -> Any:
        self.seen = None
        try:
            async with _tall(page):
                seen = self.seen = await look(page, self.job, F.origin(self.job, self.given)[n], job.steps[n], values, exc)
            if seen is None or not seen["sure"] or not settings()["auto_repair"]:
                raise exc
            new = repaired(self.job, seen, seen["guess"])
        except Exception:  # noqa: BLE001 - without a picture the run ends as it did before
            raise exc from None
        line = "" if seen["front"] else new.steps[seen["step"]]
        if not line:
            await H.clear(page, new)
        try:
            got = await W._step(page, job, n, values, set(), H.again(line, job.steps[n]) if line else "")
        except W.WebJobError as why:
            if "performing" in why.log:  # it was clicked: whether that was enough, only the site can tell
                self.seen = None
                raise why from None
            raise exc from None
        name = seen["controls"][seen["guess"]]["name"]
        job.fixes.append({"step": H.general(job.steps[n]), "instead": H.general(line)} if line else new.fixes[-1])  # for the next entries of a list
        self.did.append({"was": seen["label"], "now": name, "front": seen["front"]})
        self.job, self.seen, self.at = new, None, {**seen, "not": [*seen.get("not", []), *(d["now"] for d in self.did)]}
        return got

    async def unread(self, page: Any, job: W.WebJob, i: int, values: dict[str, str], exc: W.WebJobError) -> None:
        """What the job reads is not where it was. Never where that is the site's word that something was saved: that is not done twice."""
        with contextlib.suppress(Exception):  # without a picture the run ends as it did before
            if self.job.acts or self.job.repeat or job.reads[i].get("many") or not (name := _named(self.job.reads[i])) or W.absent(exc.page, job.reads[i], values) or W.nothing(exc.page):
                return
            if parse(job.steps[job.reads[i]["step"]])[-1][0] != "evaluate" and not await page.locator("input[type=password]:visible").count():
                async with _tall(page):
                    self.seen = await look_for_text(page, self.job, i, name, values, exc.page)

    def end(self) -> list[dict[str, Any]]:
        """The run ended well: what was repaired in it stays, unless the flow was changed meanwhile. Gives what was repaired."""
        now = W.load(self.job.name)
        if self.did and now and now.steps == self.first.steps:
            put(now, replace(now, steps=self.job.steps, fixes=self.job.fixes), self.at)
        return self.did


def copy(job: W.WebJob) -> W.WebJob:
    return replace(job, fixes=list(job.fixes))


async def look(page: Any, whole: W.WebJob, n: int, line: str, values: dict[str, str], exc: W.WebJobError) -> dict[str, Any] | None:
    """The page as it is now: its picture, and what the step could mean on it."""
    front = "intercepts pointer events" in exc.log
    await page.evaluate("() => window.scrollTo(0, 0)")
    code = shown.SCRIPT.read_text(encoding="utf-8").replace("__WORDS__", '{"list": true}', 1)
    controls: list[dict[str, Any]] = []
    for frame in page.frames:
        at, css = {"x": 0, "y": 0}, ""
        if frame != page.main_frame:
            if frame.parent_frame != page.main_frame:
                continue
            with contextlib.suppress(Exception):
                at, css = await (await frame.frame_element()).bounding_box(), shown.frame_css(frame)
            if not at or not css:
                continue
        with contextlib.suppress(Exception):
            controls += [{**c, "x": c["x"] + at["x"], "y": c["y"] + at["y"], "frame": css} for c in await frame.evaluate(code)]
    does = "click" if front else parse(line)[-1][0]
    controls = [c for c in controls if _fits(c, does, line) and c["y"] < TALLEST][:MOST]
    if not controls:
        return None
    picture = await _picture(page)
    guess, sure = _guess(whole, n, F.control(W.filled(line, values)), controls, front)
    if guess >= 0 and controls[guess]["name"] in (home.read_json(_file(whole.name), None) or {}).get("not", []):
        guess, sure = -1, False
    names = {k: v for k, v in values.items() if not k.startswith("login.") and k in whole.inputs}
    names |= {k.partition(".")[0]: v for k, v in values.items() if re.search(rf"<<\s*{re.escape(k)}\s*[|>]", line) and re.fullmatch(r"\w+\.\d+", k)}
    return {"id": uuid.uuid4().hex[:12], "step": n, "line": whole.steps[n], "label": F.fact(whole, n)["label"], "kind": F.fact(whole, n)["kind"], "front": front,
            "host": urlparse(page.url).netloc, "values": names, **picture, "guess": guess, "sure": sure, "controls": controls}


def _named(read: dict[str, Any]) -> str:
    """The one thing that a read is about. Nothing for one that only checks what the page says, or reads several."""
    names = list(re.compile(W.HOLE.sub("x", read["pattern"])).groupindex)
    return names[0] if len(names) == 1 else ""


async def look_for_text(page: Any, whole: W.WebJob, i: int, name: str, values: dict[str, str], text: str) -> dict[str, Any] | None:
    """The page on which an answer was not found: its picture, its texts, and the one that it could be."""
    await page.evaluate("() => window.scrollTo(0, 0)")
    said = " ".join(text.split())
    texts = [c for c in await page.evaluate(TEXT, [TEXTS, TALLEST]) if c["name"] in said]
    if not texts:
        return None
    n = whole.reads[i]["step"]
    values = {k: v for k, v in values.items() if k in whole.inputs}
    seen = {"id": uuid.uuid4().hex[:12], "step": n, "line": whole.steps[n], "read": i, "label": name.replace("_", " "), "kind": "answer", "front": False,
            "host": urlparse(page.url).netloc, "values": values, "guess": -1, "sure": False, **await _picture(page), "controls": texts, "text": text}
    words = [w for w in re.findall(r"[^\W\d_]{4,}", whole.title) if w.casefold() not in {v.casefold() for v in values.values()}]
    guess = R.likely(text, [name, *words])
    if guess and guess not in (home.read_json(_file(whole.name), None) or {}).get("not", []):
        point(seen, guess)
    return seen


def point(seen: dict[str, Any], value: str) -> bool:
    """Points at a value on the page of an answer that was not found, when it can be found there again."""
    value = " ".join(value.split())
    try:
        R.pattern_for(seen["text"], value, _word(seen), seen["values"], general=True)
    except R.NotFound:
        return False
    at = next((k for k, c in enumerate(seen["controls"]) if c["name"] == value), next((k for k, c in enumerate(seen["controls"]) if value in c["name"]), -1))
    if at < 0 or seen["controls"][at]["name"] != value:  # a part of a text, or one further down than the picture
        place = seen["controls"][at] if at >= 0 else {"x": 0, "y": 0, "w": 0, "h": 0}
        seen["controls"].append({"css": "", **place, "name": value})
        at = len(seen["controls"]) - 1
    seen["guess"] = at
    return True


def _word(seen: dict[str, Any]) -> str:
    return seen["label"].replace(" ", "_")


@contextlib.asynccontextmanager
async def _tall(page: Any) -> AsyncIterator[None]:
    """A window as high as the picture, for a long page: a picture that goes beyond the window takes 16 seconds on one of 50,000 pixels, this one 0.1."""
    was, long = page.viewport_size, await page.evaluate("() => document.documentElement.scrollHeight") > LONG
    if was and long:
        await page.set_viewport_size({"width": was["width"], "height": TALLEST})
    try:
        yield
    finally:
        if was and long:
            await page.set_viewport_size(was)


async def _picture(page: Any) -> dict[str, Any]:
    """The page from its top on. A page that gives no picture in time is asked about without one."""
    from playwright.async_api import Error as PlaywrightError

    width, height, view = await page.evaluate("() => [document.documentElement.clientWidth, Math.max(document.documentElement.scrollHeight, window.innerHeight), window.innerHeight]")
    height = min(height, TALLEST)
    how: dict[str, Any] = {"full_page": True} if height > view else {}
    try:
        picture = await page.screenshot(type="jpeg", quality=60, clip={"x": 0, "y": 0, "width": width, "height": height}, timeout=5000, style="img { color: transparent }", **how)
    except PlaywrightError:
        return {"width": width, "height": height, "picture": ""}
    return {"width": width, "height": height, "picture": "data:image/jpeg;base64," + base64.b64encode(picture).decode()}


def _fits(c: dict[str, Any], does: str, line: str) -> bool:
    """Whether the step can do on this control what it does. A password only ever goes into a password field."""
    if does in ("fill", "pressSequentially", "clear"):
        return bool(c["field"]) and c["secret"] == ("<<login.password>>" in line)
    if does == "selectOption":
        return bool(c["select"])
    if does in ("check", "uncheck", "setChecked"):
        return c["type"] in ("checkbox", "radio")
    if does == "press":
        return bool(c["field"])
    return not c["field"] and not c["select"]


def _guess(job: W.WebJob, n: int, was: dict[str, str], controls: list[dict[str, Any]], front: bool) -> tuple[int, bool]:
    """(the control that the step means now, or -1, and whether that is beyond doubt)."""
    if front:
        closing = [k for k, c in enumerate(controls) if CLOSES.fullmatch(c["name"].strip())]
        return (closing[0], True) if closing else (-1, False)
    others = {(f["role"], f["label"]) for k in range(len(job.steps)) if k != n for f in [F.fact(job, k)]}  # a control of another step is not this one
    free = [k for k, c in enumerate(controls) if (c["role"], _bare(c["name"])) not in others]
    order = sorted(((_alike(was, controls[k]), k) for k in free), reverse=True)
    if order and order[0][0] >= ALIKE and (len(order) == 1 or order[0][0] - order[1][0] >= AHEAD):
        score, k = order[0]
        more = _risky(controls[k]["name"]) - _risky(was["label"])
        said = any(not re.search(r"\(\?P<", r["pattern"]) and r["step"] >= n for r in job.reads)  # the page itself says that it worked
        return k, score >= SURE and not more and (said or not (W.acts(job.steps[n]) or H.sends(job, n)))
    forms = [k for k in free if controls[k]["submit"]]
    if n and len(forms) == 1 and parse(job.steps[n - 1])[-1][0] in H.TYPES and parse(job.steps[n])[-1][0] == "click":
        return forms[0], False  # the one button that sends what was just typed: likely, but it says something else now
    if len(free) == 1 and controls[free[0]]["name"] and not _risky(controls[free[0]]["name"]) - _risky(was["label"]):
        return free[0], False  # there is nothing else on the page that it could be
    return -1, False


def _bare(name: str) -> str:
    return name.strip().rstrip(":*").strip()


def _risky(name: str) -> set[str]:
    """What a control says that it does to the site."""
    return {w.casefold() for r in (H.SENDS, W.ACTS) for w in r.findall(name)}


def _alike(was: dict[str, str], c: dict[str, Any]) -> float:
    a, b = was["label"].casefold(), _bare(c["name"]).casefold()
    if not a or not b:
        return 0
    words, ratio = (set(re.findall(r"\w+", a)), set(re.findall(r"\w+", b))), SequenceMatcher(None, a, b).ratio()
    shared = 0.8 * len(words[0] & words[1]) / max(1, min(map(len, words)))
    if words[0] & words[1] and {MEANS.get(w, w) for w in words[0]} == {MEANS.get(w, w) for w in words[1]}:
        shared = 0.95  # "Add customer" and "New customer"
    same = 0.05 if was["role"] == c["role"] else 0
    stem = len(os.path.commonprefix([a, b]))
    return max(ratio if ratio >= 0.8 else 0, shared, 0.65 if stem >= 4 and stem >= 0.6 * min(len(a), len(b)) else 0) + same


# What the person set ----------------------------------------------------------------------------------------------------


def settings(**change: bool) -> dict[str, bool]:
    """Kept next to the runs, because the engine, a schedule and an agent all run flows."""
    file = home.folder() / "settings.json"
    now = {"auto_repair": False, **(home.read_json(file, None) or {})}
    if change:
        now |= {k: bool(v) for k, v in change.items() if k in ("auto_repair",)}
        home.write(file, json.dumps(now))
    return now


# What is kept until it is repaired --------------------------------------------------------------------------------------


def _file(flow: str) -> Path:
    from nightskill import jobs

    return home.folder() / "repair" / f"{jobs.path(flow).stem}.json"


def keep(flow: str, seen: dict[str, Any], given: dict[str, Any] | None) -> None:
    """`given`: the values of the run, to do it again. None for a table, which knows by itself which rows are left."""
    no = (home.read_json(_file(flow), None) or {}).get("not", [])
    home.write(_file(flow), json.dumps({**seen, "given": given, "not": no}, ensure_ascii=False))


def forget(flow: str) -> None:
    _file(flow).unlink(missing_ok=True)


def _before(flow: str) -> Path:
    return _file(flow).with_suffix(".before.json")


def put(old: W.WebJob, new: W.WebJob, seen: dict[str, Any]) -> None:
    """Saves the repaired flow, and what it was, so that it can be taken back."""
    W.save(new)
    home.write(_before(new.name), json.dumps({"old": old.as_dict(), "new": new.steps, "reads": new.reads, "seen": seen}, ensure_ascii=False))
    forget(new.name)


def undo(job: W.WebJob) -> W.WebJob:
    """The flow as it was before the last repair. What was chosen then is not chosen by itself again."""
    was = home.read_json(_before(job.name), None)
    if not was or was["new"] != job.steps or was["seen"]["kind"] == "answer" and was["reads"] != job.reads:
        raise RepairError("there is nothing to take back")
    seen = was["seen"]
    old = replace(job, reads=was["old"]["reads"]) if seen["kind"] == "answer" else replace(job, steps=was["old"]["steps"], fixes=was["old"].get("fixes") or [])
    W.save(old)
    home.write(_file(job.name), json.dumps({**seen, "guess": -1, "sure": False, "not": [*seen.get("not", []), *([seen["controls"][seen["guess"]]["name"]] if seen["guess"] >= 0 else [])]},
                                           ensure_ascii=False))
    _before(job.name).unlink(missing_ok=True)
    return old


def placed(job: W.WebJob) -> bool:
    """Whether the last repair said where an answer is, so that it can be taken back when that was wrong."""
    was = home.read_json(_before(job.name), None)
    return bool(was and was["seen"]["kind"] == "answer" and was["new"] == job.steps and was["reads"] == job.reads)


def gone(flow: str) -> None:
    """The flow is removed."""
    forget(flow)
    _before(flow).unlink(missing_ok=True)


def waiting(job: W.WebJob) -> dict[str, Any] | None:
    """What waits for a click, when the step is still the one that did not work."""
    if not (file := _file(job.name)).exists():
        return None
    seen = home.read_json(file, None)
    if seen and seen["kind"] == "answer" and (seen["read"] >= len(job.reads) or _named(job.reads[seen["read"]]) != _word(seen)):
        return None
    return seen if seen and seen["step"] < len(job.steps) and job.steps[seen["step"]] == seen["line"] else None


def told(job: W.WebJob) -> dict[str, Any] | None:
    """The same without the picture, for the list of the flows. `names`: each control once, the likely one first."""
    if (seen := waiting(job)) is None:
        return None
    order = sorted(range(len(seen["controls"])), key=lambda k: k != seen["guess"])
    if seen["kind"] == "answer":  # what stands behind a word of the question comes first
        near = [k for k, c in enumerate(seen["controls"]) if seen["label"].casefold() in c["name"].casefold()]
        order.sort(key=lambda k: (k != seen["guess"], min((k - n for n in near if k >= n), default=len(seen["controls"]))))
    names: dict[str, int] = {}
    for k in order:
        names.setdefault(seen["controls"][k]["name"][:80] or seen["controls"][k]["css"], k)
    guess = seen["controls"][seen["guess"]]["name"][:80] if seen["guess"] >= 0 else ""
    return {**{k: seen[k] for k in ("id", "step", "label", "kind", "front")}, "guess": guess, "pick": seen["guess"], "names": [{"pick": k, "name": n} for n, k in list(names.items())[:60]]}


def repaired(job: W.WebJob, seen: dict[str, Any], pick: int) -> W.WebJob:
    """The job with the step on the control that the person chose."""
    if not 0 <= pick < len(seen["controls"]):
        raise RepairError("there is no such control")
    c, n, line = seen["controls"][pick], seen["step"], seen["line"]
    if seen["kind"] == "answer":
        i, name = seen["read"], _word(seen)
        if i >= len(job.reads) or _named(job.reads[i]) != name:
            raise RepairError("this flow reads something else now")
        try:
            pattern = R.pattern_for(seen["text"], c["name"], name, seen["values"], general=True)
        except R.NotFound:
            raise RepairError(f"nothing next to {c['name'][:80]!r} says what it is", "unlabelled") from None
        read, more = job.reads[i], [pattern]
        # Both times it stood in the same way under another entry of a list: then the first one is meant on the next page, too.
        if (first := R.same_kind(pattern, c["name"], name)) and first in [R.same_kind(p, c["name"], name) for p in (read["pattern"], *read.get("else", []))]:
            m = re.search(first, seen["text"], re.M)
            more += [first] if m and m.group(name).strip() == c["name"].strip() else []
        return replace(job, reads=[*job.reads[:i], {**read, "else": [*read.get("else", []), *more]}, *job.reads[i + 1:]])
    if seen["front"]:  # the control is there, but something is in front of it: that is closed first, whenever it is there
        out = replace(job, fixes=list(job.fixes))
        H.keep(out, [{"first": [f"await page.{shown.locator({**c, 'op': 'click'}, {})}.click();"]}])
        return out
    does = parse(line)[-1][0]
    held = {name for name, _ in W.HOLE.findall(json.dumps(parse(line)[:-1], default=str))}  # a step about one entry stays about it
    made = f"await page.{shown.locator({**c, 'op': 'click'}, {k: v for k, v in seen['values'].items() if k in held})}{line[line.rindex(f'.{does}('):]}"
    if any(f"<<{name}" not in made for name in held):
        raise RepairError("this step is about something that is different each time, and this control does not say it")
    if not W.understood(made):
        raise RepairError("this control has no name that can be found again")
    return replace(job, steps=[*job.steps[:n], made, *job.steps[n + 1:]], fixes=[f for f in job.fixes if f.get("step") != H.general(line)])
