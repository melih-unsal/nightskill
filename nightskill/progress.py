"""The live status line of a run in the terminal: what it does, how far it is, and what it has cost so far.

    exploring  groups 2/5  steps 34  $0.12 of $0.50 [######--------------] 24%  3:12

It stays at the bottom of the terminal while the run's events print above it. It is on by default whenever the
output is a terminal; NIGHTSKILL_NO_PROGRESS=1 turns it off. Without a terminal (a pipe, CI) nothing is drawn,
and the cost is printed as a line each time another tenth of the budget is spent.
"""

from __future__ import annotations

import os
import time
from typing import Any

from rich.console import Console
from rich.live import Live
from rich.text import Text

BAR_WIDTH = 20


def enabled_for(console: Console) -> bool:
    if os.environ.get("NIGHTSKILL_NO_PROGRESS", "").lower() in ("1", "true", "yes", "on"):
        return False
    return console.is_terminal


def cost_bar(cost: float, budget: float, width: int = BAR_WIDTH) -> tuple[str, int]:
    """The filled bar and the percentage of the budget spent (capped at 100)."""
    frac = 0.0 if budget <= 0 else max(0.0, min(1.0, cost / budget))
    filled = round(frac * width)
    return "#" * filled + "-" * (width - filled), round(frac * 100)


def clock(seconds: float) -> str:
    seconds = int(max(0, seconds))
    h, rest = divmod(seconds, 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


class RunBar:
    """The live line. Feed it with update() (from the run's events or from polling the run) and stop() it at
    the end. Safe to use when it is not drawn: update() then only keeps the numbers."""

    def __init__(self, console: Console, budget_usd: float = 0.0, *, enabled: bool | None = None,
                 started: float | None = None) -> None:
        self.console = console
        self.enabled = enabled_for(console) if enabled is None else enabled
        self.budget = float(budget_usd or 0)
        self.cost = 0.0
        self.phase = "starting"
        self.groups_done = 0
        self.groups_total = 0
        self.steps = 0
        self.verified: int | None = None
        self.targets: tuple[int, int] | None = None  # (reached, total) for a run with the user's targets
        self.started = started if started is not None else time.monotonic()
        self._live: Live | None = None
        self._printed_tenth = -1

    # state ---------------------------------------------------------------------------------------------

    def update(self, *, cost: float | None = None, budget: float | None = None, phase: str | None = None,
               groups_done: int | None = None, groups_total: int | None = None, steps: int | None = None,
               verified: int | None = None) -> None:
        if cost is not None:
            self.cost = float(cost)
        if budget is not None:
            self.budget = float(budget)
        if phase:
            self.phase = phase
        if groups_done is not None:
            self.groups_done = groups_done
        if groups_total is not None:
            self.groups_total = groups_total
        if steps is not None:
            self.steps = steps
        if verified is not None:
            self.verified = verified
        if self._live is not None:
            self._live.update(self.render())
        elif not self.enabled and cost is not None and self.budget > 0:
            self._print_cost_line()

    def on_event(self, event: dict[str, Any]) -> None:
        """Takes what a run event says about progress (plan, groups, steps, generation, budget)."""
        t, p = event.get("type"), event.get("payload") or {}
        if t == "plan":
            groups = p.get("groups") or []
            if p.get("targets"):
                self.targets = (sum(bool(x.get("reached")) for x in p["targets"]), len(p["targets"]))
            self.update(phase="exploring", groups_total=len(groups),
                        groups_done=sum(g.get("status") in ("done", "failed", "skipped") for g in groups))
        elif t == "research" and p.get("phase") in ("step", "done"):
            self.update(phase="researching")
        elif t == "home":
            self.update(phase="first look")
        elif t == "survey":
            self.update(phase="surveying the menus")
        elif t == "group_status" and p.get("status") in ("done", "failed", "skipped"):
            self.update(groups_done=min(self.groups_done + 1, max(self.groups_total, self.groups_done + 1)))
        elif t == "action":
            self.update(steps=self.steps + 1)
        elif t == "generation":
            phase = p.get("phase")
            if phase == "testing":
                self.update(phase="testing tools")
            elif phase == "done":
                self.update(phase="done", verified=int(p.get("verified") or 0))
            elif phase:
                self.update(phase="generating")
        elif t == "budget_reached":
            self.update(phase="generating", cost=float(p.get("cost_usd") or self.cost))
        elif t == "run_status" and p.get("status"):
            self.update(phase=str(p["status"]))

    # drawing --------------------------------------------------------------------------------------------

    def text(self) -> str:
        parts = [f"{self.phase:<10}"]
        if self.targets:
            parts.append(f"targets {self.targets[0]}/{self.targets[1]}")
        if self.groups_total:
            parts.append(f"groups {self.groups_done}/{self.groups_total}")
        if self.steps:
            parts.append(f"steps {self.steps}")
        if self.verified is not None:
            parts.append(f"{self.verified} tools verified")
        if self.budget > 0:
            bar, pct = cost_bar(self.cost, self.budget)
            parts.append(f"${self.cost:.2f} of ${self.budget:.2f} [{bar}] {pct}%")
        else:
            parts.append(f"${self.cost:.2f}")
        parts.append(clock(time.monotonic() - self.started))
        return "  ".join(parts)

    def render(self) -> Text:
        pct = 0 if self.budget <= 0 else self.cost / self.budget
        style = "red" if pct >= 0.9 else "yellow" if pct >= 0.6 else "cyan"
        return Text(self.text(), style=style)

    def _print_cost_line(self) -> None:
        tenth = int(min(1.0, self.cost / self.budget) * 10)
        if tenth > self._printed_tenth:
            self._printed_tenth = tenth
            self.console.print(f"cost   ${self.cost:.2f} of ${self.budget:.2f} ({tenth * 10}%)", highlight=False)

    def start(self) -> RunBar:
        if self.enabled and self._live is None:
            self._live = Live(self.render(), console=self.console, refresh_per_second=2, transient=True)
            self._live.start()
        return self

    def stop(self) -> None:
        if self._live is not None:
            self._live.stop()
            self._live = None

    def __enter__(self) -> RunBar:
        return self.start()

    def __exit__(self, *exc: Any) -> None:
        self.stop()


class TableBar:
    """The bar of `nightskill run TOOL --from FILE`: rows done, what became of them, and the time that is left.

        add_expense ━━━━━━━━━━━━━━━━━━━━────────  87/120  85 done, 1 failed, 1 unsure  0:58 left

    Without a terminal it prints a line for each tenth of the rows."""

    def __init__(self, console: Console, name: str, total: int, *, enabled: bool | None = None) -> None:
        from rich.progress import BarColumn, MofNCompleteColumn, Progress, TextColumn

        self.console, self.total, self.ran = console, total, 0
        self.enabled = enabled_for(console) if enabled is None else enabled
        self.count = {"done": 0, "failed": 0, "unsure": 0}
        self.started, self._tenth = time.monotonic(), 0
        self.progress = Progress(TextColumn("{task.description}", markup=False), BarColumn(), MofNCompleteColumn(),
                                 TextColumn("{task.fields[said]}", markup=False), console=console, disable=not self.enabled)
        self.task = self.progress.add_task(name, total=total, said="")

    def __enter__(self) -> "TableBar":
        self.progress.start()
        return self

    def __exit__(self, *_: object) -> None:
        self.progress.stop()

    def said(self) -> str:
        counts = ", ".join(f"{n} {k}" for k, n in self.count.items() if n or k == "done")
        left = (time.monotonic() - self.started) / self.ran * (self.total - self.ran) if self.ran else 0
        return counts + (f"  {clock(left)} left" if self.ran >= 2 and self.ran < self.total else "")

    def row(self, line: int, said: dict[str, str]) -> None:
        self.ran += 1
        self.count[said["status"]] += 1
        self.progress.update(self.task, completed=self.ran, said=self.said())
        if said["status"] != "done":
            self.console.print(f"row {line} {said['status']}: {said.get('detail', '')[:200]}", style="yellow", highlight=False,
                               markup=False)
        if not self.enabled and self.ran * 10 // self.total > self._tenth:
            self._tenth = self.ran * 10 // self.total
            self.console.print(f"{self.ran}/{self.total} rows: {self.said()}", highlight=False)
