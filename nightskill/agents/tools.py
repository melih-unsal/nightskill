"""Tool registry for sub-agents.

The orchestrator gives every task group an explicit subset of these tools.
The explorer only sees (and can only use) the tools of its group: a planned
action that uses any other tool is dropped and logged.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ToolSpec:
    name: str
    category: str  # action | perception | memory | navigation | meta
    args: str
    description: str
    cost: str = "free"


TOOLS: dict[str, ToolSpec] = {
    t.name: t
    for t in [
        ToolSpec("click", "action", "element_id", "Click an element from the current screen."),
        ToolSpec("double_click", "action", "element_id", "Double click an element (open, edit in place)."),
        ToolSpec("type", "action", "element_id, text", "Click a text field and type text. Use safe dummy data only."),
        ToolSpec("key", "action", "keys", "Press keys, xdotool syntax: Return, Escape, Tab, ctrl+s, alt+f (cmd+s on macOS)."),
        ToolSpec("select", "action", "element_id, text", "Choose an option of a combo box by its visible text."),
        ToolSpec("scroll", "action", "text (up|down)", "Scroll the focused area."),
        ToolSpec("drag", "action", "element_id, text (x1,y1 -> x2,y2)",
                 "Press the mouse inside an element, move and release: draw a shape on a canvas, move a slider, a card "
                 "or a window. The points are fractions of the element's box, 0 to 1, e.g. '0.3,0.3 -> 0.6,0.6'."),
        ToolSpec("draw", "action", "text (x,y x,y; x,y x,y), keys (drag | clicks)",
                 "Image editors (a paint canvas with a readout of where the pointer is): move the mouse through points "
                 "given in the image's own pixels, whatever the zoom. keys 'drag' (default) holds the button along each "
                 "stroke: a brush stroke, or a box from one corner to the other (ellipse select, gradient); 'clicks' "
                 "clicks each point: the corners of a free selection. ';' starts a new stroke, e.g. '100,80 300,120; "
                 "50,400 60,420'. Choose the tool first (from its menu). The screens show no pixels: the result says how much "
                 "of the canvas changed."),
        ToolSpec("open_url", "action", "text (path of this site)",
                 "Web apps only: open a page of this site by path, for example the href of a link (/settings, #/active). "
                 "Links marked 'leaves the app' are never followed."),
        ToolSpec(
            "look_at_screen",
            "perception",
            "text (question)",
            "Vision fallback: send a screenshot to a vision model and get the visible controls with positions. "
            "Only when the accessibility tree is missing or does not show what you need.",
            cost="expensive",
        ),
        ToolSpec(
            "vision_click",
            "perception",
            "text (description of the control)",
            "Vision fallback: locate a control on the screenshot by description and click it.",
            cost="expensive",
        ),
        ToolSpec(
            "solve_captcha",
            "perception",
            "",
            "Web apps: solve the CAPTCHA on this page (read a distorted code and type it, tick an 'I am not a robot' "
            "box, pick the tiles of an image puzzle). Pages are solved on their own when they open; use this only "
            "when a CAPTCHA is still on the screen.",
            cost="expensive",
        ),
        ToolSpec("memory_open", "memory", "text (page name)",
                 "Read a page of the app's manual: what a screen is for, how to do each task there, what goes wrong."),
        ToolSpec("memory_search", "memory", "text (query)", "Semantic search in what nightskill already knows (L2)."),
        ToolSpec("memory_grep", "memory", "text (regex)", "Exact text search in memory (ripgrep over L2 notes)."),
        ToolSpec("backtrack", "navigation", "", "Leave this screen: go back to the closest screen that still has unexplored actions."),
        ToolSpec("reset_app", "navigation", "", "Restart the app from a clean state (when it is stuck or broken)."),
        ToolSpec("finish", "meta", "text (reason)", "End this task group: the objective is reached or nothing useful is left."),
    ]
}

ACTION_TOOLS = {n for n, t in TOOLS.items() if t.category == "action"}
DEFAULT_TOOLS = ["click", "double_click", "type", "key", "select", "drag", "draw", "memory_open", "memory_search", "memory_grep", "backtrack", "finish"]
VISION_TOOLS = ["look_at_screen", "vision_click", "solve_captcha"]


def validate(tools: list[str]) -> list[str]:
    """Keep known tools, always allow finish and backtrack (the agent must be able to stop)."""
    out = [t for t in dict.fromkeys(tools) if t in TOOLS]
    if "memory_open" not in out and any(TOOLS[t].category == "memory" for t in out):
        out.append("memory_open")  # its memory lists the pages: it must be able to read them
    for must in ("finish", "backtrack"):
        if must not in out:
            out.append(must)
    return out


def render_tools(tools: list[str]) -> str:
    lines = []
    for name in tools:
        t = TOOLS[name]
        args = f"({t.args})" if t.args else "()"
        cost = " [costly, use sparingly]" if t.cost == "expensive" else ""
        lines.append(f"- {name}{args}: {t.description}{cost}")
    return "\n".join(lines)


def catalog() -> str:
    return render_tools(list(TOOLS))
