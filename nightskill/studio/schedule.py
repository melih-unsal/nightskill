"""When a flow runs by itself: at a time of the day, on some days of the week. The engine asks once in a while what is due.

The computer may have been off or asleep at that time. Then the flow runs once when it is back, but not when half a day has gone by."""

from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from nightskill.studio import home

LATE = timedelta(hours=12)


class ScheduleError(ValueError):
    """Not a time or a day."""


def _file() -> Path:
    return home.folder() / "schedule.json"


def every() -> list[dict[str, Any]]:
    return [e for e in home.read_json(_file(), []) if isinstance(e, dict) and e.get("id")]


def _keep(entries: list[dict[str, Any]]) -> None:
    import json

    home.write(_file(), json.dumps(entries, indent=1, ensure_ascii=False))


def put(entry: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """Adds it, or changes the one with its id. A new time counts from now on."""
    at, days = str(entry.get("at") or ""), entry.get("days", list(range(7)))
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", at):
        raise ScheduleError(f"{at!r} is not a time of the day such as 08:30")
    if not isinstance(days, list) or not days or not all(isinstance(d, int) and 0 <= d <= 6 for d in days):
        raise ScheduleError("choose at least one day")
    out = {"id": str(entry.get("id") or uuid.uuid4().hex[:12]), "flow": str(entry["flow"]), "at": at, "days": sorted(set(days)), "on": entry.get("on", True) is not False,
           "given": dict(entry.get("given") or {}), "table": str(entry.get("table") or ""), "columns": dict(entry.get("columns") or {}), "blanks": bool(entry.get("blanks")), "lists": dict(entry.get("lists") or {}), "last": (now or datetime.now()).isoformat(timespec="seconds")}
    _keep([*(e for e in every() if e["id"] != out["id"]), out])
    return out


def delete(ident: str = "", flow: str = "") -> None:
    _keep([e for e in every() if not (e["id"] == ident or flow and e["flow"] == flow)])


def rename(old: str, new: str) -> None:
    _keep([{**e, "flow": new} if e["flow"] == old else e for e in every()])


def before(entry: dict[str, Any], now: datetime) -> datetime | None:
    """The last time it should have run, until now."""
    hour, minute = map(int, entry["at"].split(":"))
    for back in range(8):
        day = (now - timedelta(days=back)).replace(hour=hour, minute=minute, second=0, microsecond=0)
        if day <= now and day.weekday() in entry["days"]:
            return day
    return None


def after(entry: dict[str, Any], now: datetime) -> datetime | None:
    """The next time it will run."""
    hour, minute = map(int, entry["at"].split(":"))
    for ahead in range(8):
        day = (now + timedelta(days=ahead)).replace(hour=hour, minute=minute, second=0, microsecond=0)
        if day > now and day.weekday() in entry["days"]:
            return day
    return None


def due(now: datetime) -> list[dict[str, Any]]:
    """What has to run now. It is marked before it starts, so a crash in the middle does not run it twice."""
    entries, out = every(), []
    for e in entries:
        when = before(e, now) if e.get("on") else None
        if when is None or when <= datetime.fromisoformat(e["last"]):
            continue
        e["last"] = now.isoformat(timespec="seconds")
        if now - when <= LATE:
            out.append(e)
        else:
            e["missed"] = when.isoformat(timespec="minutes")
    if out or any("missed" in e for e in entries):
        _keep(entries)
    return out


def shown(now: datetime | None = None) -> list[dict[str, Any]]:
    now = now or datetime.now()
    return [{**e, "next": n.isoformat(timespec="minutes") if e.get("on") and (n := after(e, now)) else ""} for e in every()]
