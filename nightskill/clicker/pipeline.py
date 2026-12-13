"""Entry point for nightskill's pipeline: one screen goal, run on a group's UIDriver.

The explorer calls this as the `screen_task` tool when the accessibility tree and the
vision fallback cannot reach a control (canvas apps, custom widgets). Nobody is asked:
risky steps are refused, human verification ends the run, and a screen that stops
changing ends it too. The result comes back as a plain dict for the explorer's memory.
"""

from __future__ import annotations

from typing import Any, Callable

from nightskill.drivers.base import UIDriver
from nightskill.models.llm import CallContext

from .graph import AgentState, build_graph, run_task
from .planner import make_nightskill_planner
from .uidriver import UIDriverScreen

# A screen goal should be short. Longer goals belong to the explorer, one step at a time.
SCREEN_TASK_STEPS = 12


async def run_screen_task(
    driver: UIDriver,
    goal: str,
    *,
    ctx: CallContext,
    max_steps: int = SCREEN_TASK_STEPS,
    on_update: Callable[[AgentState], Any] | None = None,
) -> dict[str, Any]:
    """Run the screen agent on the driver until the goal is done, it is stuck, or the step budget ends."""
    graph = build_graph(UIDriverScreen(driver), make_nightskill_planner(ctx), confirm=None)
    final = await run_task(graph, goal, max_steps=max_steps, auto_confirm=False, on_update=on_update)
    return {
        "status": final.get("status") or "max_steps",
        "steps": final.get("step_count", 0),
        "error": final.get("error") or "",
        "history": list(final.get("history", [])),
    }
