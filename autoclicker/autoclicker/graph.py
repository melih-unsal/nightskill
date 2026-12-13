"""The LangGraph agent loop: observe, plan, review, confirm, act, repeat."""

from __future__ import annotations

from typing import Callable, TypedDict

from langgraph.graph import END, START, StateGraph

from .actions import Step
from .planner import Planner
from .safety import CONFIRM, RETRY, RUN, STOP, review, stop_requested
from .screen import Driver

Confirm = Callable[[Step, str], bool]


class AgentState(TypedDict, total=False):
    task: str
    max_steps: int
    stop_file: str | None
    dry_run: bool
    auto_confirm: bool
    image: str
    width: int
    height: int
    pending: Step | None
    verdict: str
    step_count: int
    history: list[str]
    status: str  # "" while running, then done, needs_human, stopped, max_steps, error or refused
    error: str


def build_graph(driver: Driver, planner: Planner, confirm: Confirm | None = None):
    """Wire the nodes. The driver, planner and confirm callback are injected so tests can fake them."""

    def observe(state: AgentState) -> dict:
        if stop_requested(state.get("stop_file")):
            return {"status": "stopped"}
        image, width, height = driver.screenshot()
        return {"image": image, "width": width, "height": height}

    def plan(state: AgentState) -> dict:
        if state["step_count"] >= state["max_steps"]:
            return {"status": "max_steps"}
        try:
            step = planner(
                state["task"], state["image"], state["history"], state["width"], state["height"]
            )
        except Exception as exc:  # a model or network failure ends the run, it is not retried blindly
            return {"status": "error", "error": f"{type(exc).__name__}: {exc}"}
        return {"pending": step}

    def check(state: AgentState) -> dict:
        step = state["pending"]
        if step.kind == "done":
            return {"status": "done", "verdict": STOP}
        if step.kind == "needs_human":
            return {"status": "needs_human", "verdict": STOP}

        verdict = review(step, state["width"], state["height"])
        update: dict = {"verdict": verdict.action}
        if verdict.action == STOP:
            # review() only stops for human verification checks.
            update["status"] = "needs_human"
            update["error"] = verdict.reason
        elif verdict.action == RETRY:
            update["history"] = state["history"] + [f"rejected: {verdict.reason}"]
            update["step_count"] = state["step_count"] + 1
        return update

    def ask(state: AgentState) -> dict:
        if state.get("auto_confirm"):
            return {"verdict": RUN}
        if confirm is None:
            return {"verdict": RETRY, "history": state["history"] + ["declined: no confirmation available"]}
        allowed = confirm(state["pending"], verdict_reason(state))
        if allowed:
            return {"verdict": RUN}
        return {
            "verdict": RETRY,
            "history": state["history"] + [f"declined by the person: {state['pending'].describe()}"],
            "step_count": state["step_count"] + 1,
        }

    def act(state: AgentState) -> dict:
        if stop_requested(state.get("stop_file")):
            return {"status": "stopped"}
        step = state["pending"]
        if state.get("dry_run"):
            performed = f"dry run, not performed: {step.describe()}"
        else:
            driver.perform(step)
            performed = step.describe()
        return {
            "history": state["history"] + [performed + (f" because {step.reason}" if step.reason else "")],
            "step_count": state["step_count"] + 1,
        }

    def verdict_reason(state: AgentState) -> str:
        return review(state["pending"], state["width"], state["height"]).reason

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


def run_task(
    graph,
    task: str,
    *,
    max_steps: int = 20,
    dry_run: bool = False,
    auto_confirm: bool = False,
    stop_file: str | None = None,
    on_update: Callable[[AgentState], None] | None = None,
) -> AgentState:
    """Run the graph to its end and return the final state.

    on_update is called with each node's partial state as it happens, so a
    caller can print progress while the run is still going.
    """
    initial: AgentState = {
        "task": task,
        "max_steps": max_steps,
        "dry_run": dry_run,
        "auto_confirm": auto_confirm,
        "stop_file": stop_file,
        "step_count": 0,
        "history": [],
        "status": "",
    }
    final: AgentState = dict(initial)
    config = {"recursion_limit": max_steps * 10 + 25}
    for update in graph.stream(initial, config=config, stream_mode="updates"):
        for partial in update.values():
            if not partial:
                continue
            final.update(partial)
            if on_update:
                on_update(partial)
    return final
