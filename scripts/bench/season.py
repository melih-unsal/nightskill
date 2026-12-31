"""One season of the football manager Bygfoot, played by Claude: with the tools nightskill learned, or with a screen only.

    python scripts/bench/season.py --arm tools --server outputs/bygfoot/mcp_server/server.py --save start.sqlite --out run1
    python scripts/bench/season.py --arm screen --save start.sqlite --out run2

Both arms start from the same saved game, get the same words and the same model, and may take the same number of steps in a
week. There is no reload and no edit of the save. What is written to --out: decisions.jsonl (each decision with its reason),
tables.jsonl (the league table after every week, read by this script and not shown to the model), steps.jsonl (every call),
season.mp4 (the screen) and result.json. The key is read from ANTHROPIC_API_KEY.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

import anthropic
import httpx
from fastmcp import Client
from fastmcp.client.transports import StdioTransport

ROOT = Path(__file__).resolve().parents[2]
MAIN = "Bygfoot Football Manager 3.0.0"
TEAM = "Hafnarfj\u00f6rdur"
LEAGUE = "Urvalsdeild"
PRICE = {"claude-haiku-5-5": (0.10, 0.50)}  # USD per million tokens; five times that for prompts over 100,000 tokens

SYSTEM = f"""You are the manager of the football club {TEAM} in Urvalsdeild, the first league of Iceland, in the game Bygfoot.
There are 12 teams and every team plays 22 league matches. The last two teams go down. Your squad is the weakest of the
league. Finish as high as you can.

You act on the game only with your tools. The game is open. Each week, look at what matters, decide, and play the next week.
What is known about the game: the skill and the fitness of the first eleven decide most of a match. Tired, injured and banned
players hurt the team, so they belong on the bench. A player who plays out of position is weaker. The boost raises the skill
but costs fitness and brings injuries and cards. Players can be bought from the transfer list until about week 28.

Rules: never start a new game, load a game or quit. Never save. There is no way back after a result.
Before every decision that changes something, call `decide` with the decision and one sentence of reasoning. Playing the week
without a change is a decision too. When you learned something that helps you in the weeks to come, call `write_notes`: you
start every week with an empty memory, your notes, your last decisions and the answer to your last call."""

OWN = [
    {"name": "decide", "description": "Write down a decision before you carry it out.", "input_schema": {
        "type": "object", "required": ["decision", "reason"], "additionalProperties": False, "properties": {
            "decision": {"type": "string", "description": "what you will do, in a few words"},
            "reason": {"type": "string", "description": "why, in one sentence"}}}},
    {"name": "write_notes", "description": "Replace your notes for the weeks to come (at most 2,500 characters).", "input_schema": {
        "type": "object", "required": ["notes"], "additionalProperties": False, "properties": {"notes": {"type": "string"}}}},
]


class Game:
    """The game on a private desktop. Only this class reads the table for the record."""

    def __init__(self, port: int, save: Path, out: Path) -> None:
        self.http = httpx.Client(base_url=f"http://127.0.0.1:{port}", timeout=120)
        self.port, self.save, self.out = port, save.resolve(), out
        env = {k: v for k, v in os.environ.items() if not k.endswith("API_KEY")}
        env |= {"NIGHTSKILL_DATA_DIR": str(out / "data"), "PYTHONPATH": str(ROOT)}
        self.daemon = subprocess.Popen([sys.executable, "-m", "nightskill", "daemon", "--private", "--port", str(port), "--slot", str(port % 97 + 110)],
                                       env=env, stdout=(out / "daemon.log").open("w"), stderr=subprocess.STDOUT)
        for _ in range(60):
            try:
                self.display = self.http.get("/health").json()["display"]
                break
            except httpx.HTTPError:
                time.sleep(1)
        home = '"$HOME/.bygfoot/saves"'
        self.app = {"name": "bygfoot", "title": "Bygfoot", "kind": "desktop", "platform": "linux", "process": "bygfoot", "wm_class": "bygfoot",
                    "startup_timeout": 40, "reset": 'rm -rf "$HOME/.bygfoot"',
                    "launch": f"mkdir -p {home}; cd {home}; cp {self.save} start.sqlite; ln -sf start.sqlite last_save.sqlite; "
                              'printf "%s" "$PWD/start.sqlite" > last_save; /opt/bygfoot/bin/bygfoot -l'}
        r = self.http.post("/launch", json={"app": self.app})
        r.raise_for_status()
        self.film = subprocess.Popen(["ffmpeg", "-loglevel", "error", "-y", "-f", "x11grab", "-framerate", "6", "-video_size", "1280x800",
                                      "-i", self.display, "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-pix_fmt", "yuv420p",
                                      str(out / "season.mp4")], stdin=subprocess.PIPE)
        self.started, self.opened_again = time.time(), 0

    def snap(self) -> dict[str, Any]:
        for n in range(60):
            s = self.http.get("/snapshot").json()
            if s.get("windows"):
                return s
            if n == 20:  # ten seconds without a window
                self.open_again()
            time.sleep(0.5)
        raise RuntimeError("the game is not there any more")

    def open_again(self) -> None:
        """After a crash, or when the player closed it: the game's own autosave, which it makes at the start of
        each match. The match after it is played again then, and result.json counts how often that was."""
        self.opened_again += 1
        saves = '"$HOME/.bygfoot/saves"'
        self.http.post("/launch", json={"app": self.app | {"reset": "",
            "launch": f'cd {saves}; cp "$(cat last_save)" again.sqlite; ln -sf again.sqlite last_save.sqlite; '
                      'printf "%s" "$PWD/again.sqlite" > last_save; /opt/bygfoot/bin/bygfoot -l'}})

    def when(self, s: dict[str, Any]) -> tuple[str, str, str] | None:
        """Season, week and round, as the status line says."""
        t = [str(x) for x in s["texts"]]
        if "Season" not in t or "Week" not in t:
            return None
        week = t[t.index("Week") + 1]
        after = t[t.index("Round") + 1] if "Round" in t else ""
        return t[t.index("Season") + 1], week if week.isdigit() else "1", after if after.isdigit() else "1"

    def click(self, role: str, name: str) -> None:
        said = self.http.post("/act", json={"kind": "click", "selector": {"role": role, "name": name}}).json()
        if not said["ok"]:
            raise RuntimeError(said["error"])
        time.sleep(0.4)

    def table(self) -> list[list[str]] | None:
        """The league table for the record. None while a question of the game is open: that is for the player to answer."""
        if self.snap()["windows"] != [MAIN]:
            return None
        rows = None
        try:
            self.click("menu", "Figures")
            self.click("menu item", "Tables")
            for t in self.snap()["tables"]:
                if "PTS" in t["columns"] and any(LEAGUE in r for r in t["rows"][:1]):
                    rows = [[r[1], r[3], *r[4:]] for r in t["rows"][1:]]
            self.click("push button", "Back to main (Esc)")
        except RuntimeError as exc:
            print(f"the record of this week: {exc}", flush=True)
        return rows

    def close(self) -> None:
        self.film.send_signal(signal.SIGINT)
        self.film.wait(timeout=30)
        self.http.post("/close")
        self.daemon.terminate()
        self.daemon.wait(timeout=20)
        shutil.rmtree(self.out / "data", ignore_errors=True)


def server_of(args: argparse.Namespace, game: Game) -> StdioTransport:
    env = {k: v for k, v in os.environ.items() if not k.endswith("API_KEY")}
    env |= {"PYTHONPATH": str(ROOT), "NIGHTSKILL_DATA_DIR": str(game.out / "data")}
    if args.arm == "tools":
        return StdioTransport(sys.executable, [str(Path(args.server).resolve())], env=env | {
            "NIGHTSKILL_SANDBOX_URL": f"http://127.0.0.1:{game.port}", "NIGHTSKILL_POLICY": "off"})
    return StdioTransport(sys.executable, [str(ROOT / "scripts/bench/screen_mcp.py")], env=env | {"SCREEN_DISPLAY": game.display})


async def play(args: argparse.Namespace) -> None:
    out = Path(args.out).resolve()
    if (out / "steps.jsonl").exists():
        sys.exit(f"{out} has a season already: every season gets its own folder")
    out.mkdir(parents=True, exist_ok=True)
    files = {n: (out / f"{n}.jsonl").open("a", encoding="utf-8") for n in ("decisions", "tables", "steps")}

    def write(name: str, **row: Any) -> None:
        files[name].write(json.dumps(row, ensure_ascii=False) + "\n")
        files[name].flush()

    api = anthropic.AsyncAnthropic(max_retries=6)
    game = Game(args.port, Path(args.save), out)
    began = time.time()
    use = {"input": 0, "output": 0, "cache_read": 0, "cache_write": 0, "calls": 0, "tool_calls": 0}
    price = PRICE[args.model]

    spent = 0.0
    notes, decided, last_answer, why_end, last_table, stuck, forgiven, owed = "", [], "", "", None, 0, 0, True

    def record() -> None:
        """The table of the week that has begun, as soon as the game shows no question."""
        nonlocal last_table, owed, why_end
        if not owed or now[0] != "1" or (table := game.table()) is None:
            return
        last_table, owed = table, False
        write("tables", season=now[0], week=now[1], round=now[2], t=round(time.time() - game.started, 1), cost=round(spent, 4), table=table)
        ours = next(r for r in table if r[1] == TEAM)
        print(f"week {now[1]}.{now[2]}  {ours}  ${spent:.3f}  {round(time.time() - began)} s", flush=True)
        if ours[2] == "22":
            why_end = "all 22 league matches are played"

    try:
        async with Client(server_of(args, game)) as mcp:
            listed = await mcp.list_tools()
            tools = OWN + [{"name": t.name, "description": (t.description or "")[:1500], "input_schema": t.input_schema} for t in listed]
            tools[-1] = tools[-1] | {"cache_control": {"type": "ephemeral"}}
            now = game.when(game.snap())
            record()
            while why_end == "":
                here = now
                brief = (f"It is season {now[0]}, week {now[1]}, round {now[2]}.\n\nYour notes:\n{notes or '(none yet)'}\n\nYour last decisions:\n"
                         + ("\n".join(f"- week {d['week']}: {d['decision']} ({d['reason']})" for d in decided[-8:]) or "(none yet)")
                         + (f"\n\nThe answer to your last call, which ended the round before:\n{last_answer}" if last_answer else "")
                         + "\n\nManage the club for this round, then play the next week.")
                messages: list[dict[str, Any]] = [{"role": "user", "content": brief}]
                for step in range(args.steps):
                    if spent > args.budget:
                        why_end = "budget"
                        break
                    r = await api.messages.create(model=args.model, max_tokens=4000, system=SYSTEM, tools=tools, messages=messages,
                                                  cache_control={"type": "ephemeral"})
                    use["calls"] += 1
                    use["input"] += r.usage.input_tokens
                    use["output"] += r.usage.output_tokens
                    use["cache_read"] += r.usage.cache_read_input_tokens or 0
                    use["cache_write"] += r.usage.cache_creation_input_tokens or 0
                    prompt = r.usage.input_tokens + (r.usage.cache_read_input_tokens or 0) + (r.usage.cache_creation_input_tokens or 0)
                    spent += (r.usage.input_tokens * price[0] + (r.usage.cache_creation_input_tokens or 0) * price[0] * 1.25
                              + (r.usage.cache_read_input_tokens or 0) * price[0] * 0.1 + r.usage.output_tokens * price[1]
                              ) / 1e6 * (5 if prompt > 100_000 else 1)
                    messages.append({"role": "assistant", "content": [b.model_dump(exclude_none=True) for b in r.content]})
                    calls = [b for b in r.content if b.type == "tool_use"]
                    said = " ".join(b.text for b in r.content if b.type == "text")
                    answers: list[dict[str, Any]] = []
                    for b in calls:
                        t = round(time.time() - game.started, 1)
                        content: Any
                        bad = False
                        if b.name == "decide" and not (b.input.get("decision") and b.input.get("reason")):
                            bad, content = True, "Not written down: give both the decision and the reason, one sentence each."
                        elif b.name == "decide":
                            row = {"season": here[0], "week": here[1], "round": here[2], "t": t, "decision": str(b.input["decision"]), "reason": str(b.input["reason"])}
                            decided.append(row)
                            write("decisions", **row)
                            content = "Written down. Now carry it out."
                        elif b.name == "write_notes":
                            notes = str(b.input.get("notes", ""))[:2500]
                            write("steps", t=t, notes=notes)
                            content = "Kept."
                        else:
                            use["tool_calls"] += 1
                            try:
                                res = await mcp.call_tool(b.name, b.input, raise_on_error=False)
                                bad = bool(res.is_error)
                                content = [{"type": "image", "source": {"type": "base64", "media_type": c.mime_type, "data": c.data}} if c.type == "image"
                                           else {"type": "text", "text": c.text[:9000]} for c in res.content if c.type in ("image", "text")]
                                content = content or "OK"
                            except Exception as exc:  # noqa: BLE001 - the model hears it, as with any MCP client
                                bad, content = True, str(exc)[:1500]
                        if b.name not in ("decide", "write_notes"):
                            # The week ends with this call, and the next one starts with an empty memory: the result of the
                            # match and what the club said to an offer stand in this answer and nowhere else.
                            last_answer = "\n".join([content] if isinstance(content, str) else [c["text"] for c in content if c["type"] == "text"])[:4000]
                        write("steps", t=t, week=here, step=step, tool=b.name, input=b.input, error=bad, text=said,
                              answer=content if isinstance(content, str) else [c.get("text", "(image)")[:3000] for c in content])
                        said = ""
                        answers.append({"type": "tool_result", "tool_use_id": b.id, "content": content, **({"is_error": True} if bad else {})})
                    if not calls:
                        write("steps", t=round(time.time() - game.started, 1), week=here, step=step, text=said)
                        answers = [{"type": "text", "text": "The week is not over: play the next week with your tools."}]
                    messages.append({"role": "user", "content": answers})
                    screen = game.snap()
                    if sacked := [t for t in map(str, screen["texts"]) if "have fired you" in t]:
                        why_end = " ".join(sacked[0].split())[:300]
                        write("steps", week=here, fired=why_end)
                        break
                    now = game.when(screen) or now
                    if [int(x) for x in now] < [int(x) for x in here]:
                        write("steps", week=here, back_to=now, game_opened_again=game.opened_again)
                        if game.opened_again == forgiven:
                            why_end = "the game went back to an older week"
                    forgiven = game.opened_again
                    if now != here:
                        break
                    record()
                    if why_end:
                        break
                if now == here and not why_end:
                    stuck += 1
                    write("steps", week=here, stuck=stuck)
                    if stuck >= 3:
                        why_end = "stuck"
                    continue
                stuck = 0
                owed = True
                record()
                if now[0] != "1":
                    why_end = why_end or "the season is over"
    finally:
        (out / "last.png").write_bytes(game.http.get("/screenshot").content)
        game.close()
        result = {"arm": args.arm, "model": args.model, "end": why_end or "stopped by an error", "seconds": round(time.time() - began), "cost_usd": round(spent, 4),
                  **use, "game_opened_again": game.opened_again, "decisions": len(decided), "table": last_table or []}
        (out / "result.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")
        print(json.dumps({k: v for k, v in result.items() if k != "table"}))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--arm", choices=["tools", "screen"], required=True)
    p.add_argument("--server", default=str(ROOT / "outputs/bygfoot/mcp_server/server.py"))
    p.add_argument("--save", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--port", type=int, default=7171)
    p.add_argument("--model", default="claude-haiku-5-5")
    p.add_argument("--steps", type=int, default=45, help="model calls at most for one week")
    p.add_argument("--budget", type=float, default=0.8)
    asyncio.run(play(p.parse_args()))
