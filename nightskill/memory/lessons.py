"""Lessons: short, generic sentences about apps built with one toolkit, carried from one app to the next.

L0 to L3 hold what was learned about one app. A lesson is about a kind of app: in a Java (Swing) app a tree row has
no name and its text is in the tooltip, whatever the app is. The OpenRocket runs had to find that out the hard way;
the next Java app should start knowing it.

Lessons are keyed by toolkit (`toolkit_key`: the AT-SPI toolkit name of the app, else the kind of app: web,
desktop), plus "any" for every app. They come from:
- the seed shipped with the package (lessons_seed.md next to this file), hand-written and true;
- the end of a learn run (`learn_from_run`): when its report shows a known pattern (the explorer went round in
  circles, a test was inconclusive), a fixed sentence for that pattern is recorded for the app's toolkit. No model
  call, and nothing from the app (no names, no content): only the fixed sentences below can be learned, so a lesson
  can never carry a secret or the user's data.

Learned lessons are kept in `<data>/memory/lessons.json`, deduplicated and capped per toolkit. The explorer and
codegen prompts get at most RENDER_MAX of them.
"""

from __future__ import annotations

import json
import os
import re
import tempfile
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any

from nightskill.config import get_settings
from nightskill.log import get_logger

log = get_logger(__name__)

SEED = Path(__file__).with_name("lessons_seed.md")
ANY = "any"
AUDIENCES = ("explore", "build", "any")  # who a lesson is for: the explorer, codegen, or both
MAX_PER_TOOLKIT = 20  # learned lessons kept per toolkit; the least confirmed go first
RENDER_MAX = 5  # lessons in one prompt: a few true sentences help, a long list is skimmed
MAX_LEN = 220

# Toolkit names as AT-SPI reports them, folded into one key per toolkit ("J2SE-access-bridge" and "java" are Java).
TOOLKITS = (("java", ("j2se", "java")), ("gtk", ("gtk", "gail")), ("qt", ("qt",)))

# The patterns a learn run can show, and the one sentence each records. Fixed text on purpose (see the module doc).
GOING_ROUND = ("explore", "Clicks often do nothing in these apps: after one click that changes nothing, use the "
                          "keyboard (Tab, arrows, Return, the menu's shortcut) instead of clicking again.")
NOT_AS_EXPECTED = ("explore", "Controls here often do not do what their name suggests: plan one step, look at what it "
                              "did, then plan the next.")
INCONCLUSIVE = ("build", "A fresh copy of these apps often already shows what a test reads: choose test arguments "
                         "whose result differs from how the app starts.")
NOT_AS_EXPECTED_MIN = 3  # unmet expectations in one run before they count as a pattern, not bad luck

# What must never be in a lesson, even one added by hand: an address, an email, a path, a long token (a key).
UNSAFE_RX = re.compile(r"(https?://|www\.|@|[/\\]\w+[/\\]|\b[A-Za-z0-9_\-]{24,}\b)")


def toolkit_key(toolkit: str = "", kind: str = "") -> str:
    """One key per toolkit, from the name the accessibility API gives; without one, the kind of app."""
    name = (toolkit or "").strip().lower()
    for key, marks in TOOLKITS:
        if any(m in name for m in marks):
            return key
    if name:
        return re.sub(r"[^a-z0-9]+", "-", name).strip("-")[:32] or "desktop"
    return "web" if kind == "web" else "desktop"


def generic(text: str) -> bool:
    """Whether a sentence may be stored as a lesson: short, plain ASCII, and nothing that points at one app or person."""
    text = (text or "").strip()
    return bool(text) and len(text) <= MAX_LEN and text.isascii() and not UNSAFE_RX.search(text)


def _norm(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


@lru_cache
def seed() -> list[dict[str, str]]:
    """The shipped lessons. Format: "## <toolkit>" headings, then "- [explore|build] sentence" lines (no tag: both)."""
    out: list[dict[str, str]] = []
    toolkit = ANY
    for line in SEED.read_text().splitlines() if SEED.exists() else []:
        if line.startswith("## "):
            toolkit = line[3:].strip().lower() or ANY
        elif line.startswith("- "):
            text, audience = line[2:].strip(), ANY
            m = re.match(r"\[(\w+)\]\s*(.*)", text)
            if m and m.group(1) in AUDIENCES:
                audience, text = m.group(1), m.group(2).strip()
            if generic(text):
                out.append({"toolkit": toolkit, "for": audience, "text": text})
    return out


def _path() -> Path:
    return get_settings().memory_dir / "lessons.json"


def learned() -> list[dict[str, Any]]:
    """The lessons learned so far, from every run. A broken file counts as none: lessons only help."""
    try:
        data = json.loads(_path().read_text())
    except (OSError, ValueError):
        return []
    items = data.get("lessons") if isinstance(data, dict) else None
    return [i for i in items or [] if isinstance(i, dict) and generic(str(i.get("text", "")))]


def _save(items: list[dict[str, Any]]) -> None:
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    # Written to a temporary file and moved: two groups finishing at once must not leave half a file.
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".lessons.", suffix=".json")
    with os.fdopen(fd, "w") as f:
        json.dump({"version": 1, "lessons": items}, f, indent=2)
    os.replace(tmp, path)


def add(toolkit: str, text: str, audience: str = ANY, run_id: str = "") -> bool:
    """Records a lesson for a toolkit key, or confirms it when it is already known. False when it is not generic.
    A run confirms a lesson once, also when it generates twice (its repair round)."""
    text = " ".join((text or "").split())
    if not generic(text) or audience not in AUDIENCES:
        return False
    toolkit = toolkit or ANY
    if any(_norm(s["text"]) == _norm(text) and s["toolkit"] in (toolkit, ANY) for s in seed()):
        return True  # the seed says it already
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")
    items = learned()
    for i in items:
        if i.get("toolkit") == toolkit and _norm(str(i.get("text", ""))) == _norm(text):
            if not run_id or i.get("run") != run_id:
                i["seen"] = int(i.get("seen") or 1) + 1
            i["last"], i["run"] = now, run_id
            break
    else:
        items.append({"toolkit": toolkit, "for": audience, "text": text, "seen": 1, "first": now, "last": now,
                      "run": run_id})
    # Over the cap, the least confirmed go, and the oldest of those: a lesson seen in many runs is the surest.
    mine = sorted((i for i in items if i.get("toolkit") == toolkit),
                  key=lambda i: (int(i.get("seen") or 1), str(i.get("last") or "")), reverse=True)
    drop = {id(i) for i in mine[MAX_PER_TOOLKIT:]}
    _save([i for i in items if id(i) not in drop])
    return True


def lessons_for(toolkit: str, audience: str) -> list[str]:
    """The lessons a prompt gets, best first: the toolkit's own (seed, then the most confirmed learned ones), then the
    ones for every app. Deduplicated, at most RENDER_MAX."""
    def fits(i: dict[str, Any]) -> bool:
        return i.get("for", ANY) in (audience, ANY)

    learned_items = sorted((i for i in learned() if fits(i)), key=lambda i: -int(i.get("seen") or 1))
    ordered: list[str] = []
    for key in dict.fromkeys([toolkit or ANY, ANY]):
        ordered += [s["text"] for s in seed() if s["toolkit"] == key and fits(s)]
        ordered += [str(i["text"]) for i in learned_items if i.get("toolkit") == key]
    out, seen = [], set()
    for text in ordered:
        if _norm(text) not in seen:
            seen.add(_norm(text))
            out.append(text)
    return out[:RENDER_MAX]


def render(toolkit: str, audience: str) -> str:
    """The lessons block of a prompt, "" when there is none."""
    return "\n".join(f"- {t}" for t in lessons_for(toolkit, audience))


# Learning at the end of a run ----------------------------------------------------------------------


def patterns(groups: list[dict[str, Any]], tests: dict[str, Any]) -> list[tuple[str, str]]:
    """The (audience, sentence) lessons a run's report shows: from its groups' results and its test results."""
    found: list[tuple[str, str]] = []
    results = [g for g in groups if isinstance(g, dict)]
    if any("without getting further" in str(g.get("finish_reason", "")) for g in results):
        found.append(GOING_ROUND)  # a group stopped going round in circles (subagent.going_round)
    if sum(int(g.get("not_as_expected") or 0) for g in results) >= NOT_AS_EXPECTED_MIN:
        found.append(NOT_AS_EXPECTED)
    if any("inconclusive" in str((v or {}).get("message", "")) for v in (tests or {}).values() if isinstance(v, dict)):
        found.append(INCONCLUSIVE)
    return found


async def app_toolkit(app: dict[str, Any]) -> str:
    """The toolkit key of an app: the one its latest explored run saw, else its kind (web, desktop)."""
    from sqlalchemy import select

    from nightskill.db.engine import get_engine
    from nightskill.db.tables import runs, task_groups

    try:
        async with get_engine().connect() as conn:
            rows = await conn.execute(
                select(task_groups.c.result).select_from(task_groups.join(runs, runs.c.id == task_groups.c.run_id))
                .where(runs.c.app == app.get("name", "")).order_by(runs.c.created_at.desc()).limit(50)
            )
            for r in rows:
                if isinstance(r.result, dict) and r.result.get("toolkit"):
                    return str(r.result["toolkit"])
    except Exception as exc:  # noqa: BLE001 - without the toolkit the prompt still gets the lessons for every app
        log.warning("app_toolkit_failed", error=str(exc)[:200])
    return toolkit_key("", app.get("kind", ""))


async def learn_from_run(run_id: str, app: dict[str, Any], tests: dict[str, Any]) -> list[str]:
    """Records the lessons the run's report shows, for the app's toolkit. Returns the sentences recorded."""
    from sqlalchemy import select

    from nightskill.db.engine import get_engine
    from nightskill.db.tables import task_groups

    async with get_engine().connect() as conn:
        groups = [r.result for r in await conn.execute(select(task_groups.c.result).where(task_groups.c.run_id == run_id))
                  if isinstance(r.result, dict)]
    toolkit = next((str(g["toolkit"]) for g in groups if g.get("toolkit")), "") or await app_toolkit(app)
    out = []
    for audience, text in patterns(groups, tests):
        if add(toolkit, text, audience, run_id):
            out.append(text)
    if out:
        log.info("lessons_learned", run_id=run_id, toolkit=toolkit, lessons=len(out))
    return out
