"""The report of a run in Telegram, for runs nobody watches.

    nightskill learn todo --lite --notify telegram       a message when the run is done
    nightskill heal todo --lite --notify telegram        a message when something broke, was repaired or did not run
    nightskill schedule todo --lite --notify telegram    the same from the daily heal

It goes to the people in NIGHTSKILL_TELEGRAM_ALLOWED_USERS, from the bot of `nightskill chat serve` (chat.py). The
chat server does not have to run for it.
"""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

from nightskill.errors import Problem

CHANNELS = ("telegram",)
MAX_LISTED = 10  # tools named in a report; the rest is a number


def problem(channel: str) -> Problem | None:
    """Why a report could not be sent there, before a run that ends with one."""
    from nightskill import chat

    if channel not in CHANNELS:
        return Problem(f"--notify does not know {channel!r}", f"use one of: {', '.join(CHANNELS)}", code=2)
    if not chat.env("NIGHTSKILL_TELEGRAM_BOT_TOKEN"):
        return Problem("--notify telegram has no bot", "make one with @BotFather in Telegram and set "
                       "NIGHTSKILL_TELEGRAM_BOT_TOKEN in .env", code=2)
    if not people():
        return Problem("--notify telegram has nobody to write to", "put your Telegram user id in "
                       "NIGHTSKILL_TELEGRAM_ALLOWED_USERS (nightskill chat serve, then write to the bot: it tells you)",
                       code=2)
    return None


def people() -> list[str]:
    from nightskill.chat import allowed_users

    return [u for u in allowed_users("telegram") if u != "*"]


def send(text: str, screenshot: str | Path | None = None) -> bool:
    """Sends the report to everybody who may use the bot. True when all got it."""
    from nightskill.chat import telegram_send

    photo = None
    if screenshot:
        try:
            photo = Path(screenshot).read_bytes()
        except OSError:
            photo = None

    async def go() -> list[bool]:
        return [await telegram_send(who, text, photo) for who in people()]

    return all(asyncio.run(go()))


def example(server_dir: Path, tools: list[str]) -> str:
    """A command to try in the chat: one of these tools with the values its test used."""
    try:
        specs = json.loads((server_dir / "tool_specs.json").read_text())
    except (OSError, ValueError):
        return ""
    calls = []
    for name in tools:
        spec = specs.get(name)
        test = next(iter((spec or {}).get("tests") or []), None)
        if test is None:
            continue
        args = [f"{a['name']}={json.dumps(a['value'], ensure_ascii=False)}" for a in test.get("args") or []]
        calls.append((not test.get("setup"), not spec.get("destructive"), bool(args), " ".join([f"run {name}", *args])))
    # one that needs nothing to be there first, then one that deletes nothing, then one with an argument
    return max(calls, key=lambda c: c[:3])[3] if calls else ""


def _named(tools: list[str]) -> str:
    more = f" and {len(tools) - MAX_LISTED} more" if len(tools) > MAX_LISTED else ""
    return ", ".join(tools[:MAX_LISTED]) + more


def _reasons(failed: dict[str, str]) -> list[str]:
    lines = [f"- {name}: {' '.join(str(why or 'its test failed').split())[:200]}" for name, why in failed.items()]
    return lines[:MAX_LISTED] + ([f"and {len(lines) - MAX_LISTED} more"] if len(lines) > MAX_LISTED else [])


def report(app: str, headline: str, *, verified: list[str] | None = None, failed: dict[str, str] | None = None,
           repaired: list[str] | None = None, cost: float | None = None, error: str = "", try_: str = "") -> str:
    lines = [f"{app}: {headline}"]
    if repaired:
        lines.append(f"Repaired: {_named(repaired)}")
    if verified:
        lines.append(f"{len(verified)} verified tool{'s' if len(verified) != 1 else ''}: {_named(verified)}")
    if failed:
        lines += [f"{len(failed)} failed:", *_reasons(failed)]
    if error:
        lines.append(f"Error: {' '.join(error.split())[:400]}")
    if cost is not None:
        lines.append(f"Cost: ${cost:.2f}" if cost >= 0.01 or not cost else f"Cost: ${cost:.4f}")
    if try_:
        lines.append(f"Try: {try_}")
    return "\n".join(lines)


def learn_report(res: dict[str, Any], server_dir: Path) -> str:
    """What a finished learning run did, from what run_lite (or the API) says of it."""
    minutes = f" in {res['seconds'] / 60:.0f} min" if res.get("seconds", 0) >= 60 else ""
    verified = res.get("verified") or []
    return report(res["app"], f"learning {res['status']}{minutes}", verified=verified, failed=res.get("failed"),
                  cost=res.get("cost_usd"), error=str(res.get("error") or ""), try_=example(server_dir, verified))


def last_screenshot(run_id: str) -> str | None:
    """The last picture the run took of the app, if it took one."""
    from nightskill.config import get_settings

    shots = Path(get_settings().runs_dir) / run_id / "shots"
    try:
        found = sorted(shots.glob("*.png"), key=lambda p: p.stat().st_mtime_ns)
    except OSError:
        found = []
    return str(found[-1]) if found else None


def saved() -> bool:
    """Whether a program started by cron finds the bot: in the .env file, not only in this shell."""
    from nightskill.setup_wizard import env_file, read_env

    kept = read_env(env_file())
    return all(kept.get(k) for k in ("NIGHTSKILL_TELEGRAM_BOT_TOKEN", "NIGHTSKILL_TELEGRAM_ALLOWED_USERS"))
