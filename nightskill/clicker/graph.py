"""The LangGraph agent loop: observe, plan, check, ask, act, repeat.

Async throughout, so the same loop runs inside nightskill's explorer (an async
pipeline on the group's UIDriver) and from the command line.
"""

from __future__ import annotations

import hashlib
from typing import Any, Awaitable, Callable, Protocol, TypedDict

from langgraph.graph import END, START, StateGraph

from .actions import Step
from .safety import CONFIRM, RETRY, RUN, STOP, review, stop_requested

# Five identical screenshots in a row means nothing the agent did changed the screen.
STUCK_AFTER = 5

Planner = Callable[[str, str, list[str], int, int], Awaitable[Step]]
Confirm = Callable[[Step, str], bool]


class Screen(Protocol):
    async def screenshot(self) -> tuple[str, int, int]:
        """Return (base64 PNG, width, height) of what the model should see."""

    async def perform(self, step: Step) -> str | None:
        """Carry out one step. Return an error text, or None when it worked."""


class AgentState(TypedDict, total=False):
    task: str
    max_steps: int
    stop_file: str | None
    dry_run: bool
    auto_confirm: bool
    image: str
    width: int
    height: int
    digest: str
    unchanged: int
    pending: Step | None
    verdict: str
    step_count: int
    history: list[str]
    status: str  # "" while running, then done, needs_human, gave_up, stuck, stopped, max_steps, refused or error
    error: str


def build_graph(screen: Screen, planner: Planner, confirm: Confirm | None = None):
    """Wire the nodes. The screen, planner and confirm callback are injected so tests and the pipeline can fake them.

    With confirm None and auto_confirm False a risky step is refused and the model is told so,
    which is how the pipeline runs: nobody is there to say yes.
    """

    async def observe(state: AgentState) -> dict:
        if stop_requested(state.get("stop_file")):
            return {"status": "stopped"}
        image, width, height = await screen.screenshot()
        digest = hashlib.sha256(image.encode()).hexdigest()[:16]
        unchanged = state.get("unchanged", 0) + 1 if digest == state.get("digest") else 0
        update: dict[str, Any] = {"image": image, "width": width, "height": height, "digest": digest, "unchanged": unchanged}
        if unchanged >= STUCK_AFTER:
            update["status"] = "stuck"
            update["error"] = f"the screen did not change for {unchanged} steps"
        return update

    async def plan(state: AgentState) -> dict:
        if state["step_count"] >= state["max_steps"]:
            return {"status": "max_steps"}
        try:
            step = await planner(
                state["task"], state["image"], state["history"], state["width"], state["height"]
            )
        except Exception as exc:  # a model or network failure ends the run, it is not retried blindly
            return {"status": "error", "error": f"{type(exc).__name__}: {exc}"}
        return {"pending": step}

    async def check(state: AgentState) -> dict:
        step = state["pending"]
        if step.kind == "done":
            return {"status": "done", "verdict": STOP}
        if step.kind == "needs_human":
            return {"status": "needs_human", "verdict": STOP, "error": step.reason}
        if step.kind == "give_up":
            return {"status": "gave_up", "verdict": STOP, "error": step.reason}

        verdict = review(step, state["width"], state["height"])
        update: dict[str, Any] = {"verdict": verdict.action}
        if verdict.action == STOP:
            # review() only stops for human verification checks.
            update["status"] = "needs_human"
            update["error"] = verdict.reason
        elif verdict.action == RETRY:
            update["history"] = state["history"] + [f"rejected: {verdict.reason}"]
            update["step_count"] = state["step_count"] + 1
        return update

    async def ask(state: AgentState) -> dict:
        if state.get("auto_confirm"):
            return {"verdict": RUN}
        pending = state["pending"]
        if confirm is None:
            return {
                "verdict": RETRY,
                "history": state["history"] + [f"refused, needs a person: {pending.describe()}. Pick a safer step."],
                "step_count": state["step_count"] + 1,
            }
        if confirm(pending, review(pending, state["width"], state["height"]).reason):
            return {"verdict": RUN}
        return {
            "verdict": RETRY,
            "history": state["history"] + [f"declined by the person: {pending.describe()}"],
            "step_count": state["step_count"] + 1,
        }

    async def act(state: AgentState) -> dict:
        if stop_requested(state.get("stop_file")):
            return {"status": "stopped"}
        step = state["pending"]
        if state.get("dry_run"):
            line = f"dry run, not performed: {step.describe()}"
        else:
            error = await screen.perform(step)
            line = step.describe() + (f" FAILED: {error}" if error else "")
        if step.reason:
            line += f" because {step.reason}"
        return {
            "history": state["history"] + [line],
            "step_count": state["step_count"] + 1,
        }

    def after_observe(state: AgentState) -> str:
        return END if state.get("status") else "plan"

    def after_plan(state: AgentState) -> str:
        return END if state.get("status") else "check"

    def after_check(state: AgentState) -> str:
        if state.get("status"):
            return END
        return {RUN: "act", CONFIRM: "ask", RETRY: "plan"}[state["verdict"]]

    def after_ask(state: AgentState) -> str:
        return "act" if state["verdict"] == RUN else "plan"

    def after_act(state: AgentState) -> str:
        return END if state.get("status") else "observe"

    graph = StateGraph(AgentState)
    graph.add_node("observe", observe)
    graph.add_node("plan", plan)
    graph.add_node("check", check)
    graph.add_node("ask", ask)
    graph.add_node("act", act)

    graph.add_edge(START, "observe")
    graph.add_conditional_edges("observe", after_observe, {"plan": "plan", END: END})
    graph.add_conditional_edges("plan", after_plan, {"check": "check", END: END})
    graph.add_conditional_edges("check", after_check, {"act": "act", "ask": "ask", "plan": "plan", END: END})
    graph.add_conditional_edges("ask", after_ask, {"act": "act", "plan": "plan"})
    graph.add_conditional_edges("act", after_act, {"observe": "observe", END: END})
    return graph.compile()


async def run_task(
    graph,
    task: str,
    *,
    max_steps: int = 20,
    dry_run: bool = False,
    auto_confirm: bool = False,
    stop_file: str | None = None,
    on_update: Callable[[AgentState], Awaitable[None] | None] | None = None,
) -> AgentState:
    """Run the graph to its end and return the final state.

    on_update gets each node's partial state as it happens. It may be a plain
    function or a coroutine function.
    """
    import inspect

    initial: AgentState = {
        "task": task,
        "max_steps": max_steps,
        "dry_run": dry_run,
        "auto_confirm": auto_confirm,
        "stop_file": stop_file,
        "step_count": 0,
        "history": [],
        "status": "",
        "unchanged": 0,
    }
    final: AgentState = dict(initial)
    config = {"recursion_limit": max_steps * 10 + 25}
    async for update in graph.astream(initial, config=config, stream_mode="updates"):
        for partial in update.values():
            if not partial:
                continue
            final.update(partial)
            if on_update:
                result = on_update(partial)
                if inspect.isawaitable(result):
                    await result
    return final
