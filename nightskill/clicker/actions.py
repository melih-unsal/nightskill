"""The step the model decides on, and the checks that run before anything is clicked."""

from __future__ import annotations

import re
from typing import Literal, Optional

from pydantic import BaseModel, Field

Kind = Literal[
    "click",
    "double_click",
    "right_click",
    "type_text",
    "press_key",
    "scroll",
    "wait",
    "done",
    "needs_human",
    "give_up",
]

POINT_KINDS = {"click", "double_click", "right_click"}
STOP_KINDS = {"done", "needs_human", "give_up"}

# Text that means a human must verify something. The agent stops there and
# hands control back; it never clicks, solves or routes around these checks.
HUMAN_CHECK = re.compile(
    r"captcha|recaptcha|hcaptcha|turnstile|cloudflare|"
    r"verify (that )?you are (a )?human|are you (a )?robot|i am not a robot|"
    r"human verification|bot check|security check",
    re.IGNORECASE,
)

# Words that mean the step changes something the user cannot take back.
RISKY_WORDS = re.compile(
    r"\b(delete|remove|erase|format|uninstall|pay|payment|purchase|buy|checkout|"
    r"send|submit|publish|transfer|confirm|sign out|log out|unsubscribe)\b",
    re.IGNORECASE,
)


class Step(BaseModel):
    """One decision for the current screen. Coordinates are screenshot pixels."""

    kind: Kind = Field(description="What to do. done: the goal is reached. needs_human: a person must act (login, verification). give_up: the goal cannot be reached from this screen.")
    x: Optional[int] = Field(default=None, description="Pixel x for click kinds.")
    y: Optional[int] = Field(default=None, description="Pixel y for click kinds.")
    text: Optional[str] = Field(default=None, description="Text for type_text, or a key name for press_key such as enter, tab, esc.")
    amount: Optional[int] = Field(default=None, description="Scroll clicks. Positive scrolls down.")
    seconds: Optional[float] = Field(default=None, description="Seconds to wait for wait.")
    label: str = Field(default="", description="Short name of the target, such as 'Next button'.")
    reason: str = Field(default="", description="Why this step moves the task forward.")
    risky: bool = Field(default=False, description="True if the step submits, pays, deletes, sends or changes account or security data.")

    def problem(self, width: int, height: int) -> Optional[str]:
        """Return why the step cannot run as written, or None if it is well formed."""
        if self.kind in POINT_KINDS:
            if self.x is None or self.y is None:
                return f"{self.kind} needs x and y"
            if not (0 <= self.x < width and 0 <= self.y < height):
                return f"point ({self.x}, {self.y}) is outside the {width}x{height} screenshot"
        if self.kind == "type_text" and not self.text:
            return "type_text needs text"
        if self.kind == "press_key" and not self.text:
            return "press_key needs a key name in text"
        if self.kind == "scroll" and not self.amount:
            return "scroll needs a non-zero amount"
        return None

    def describe(self) -> str:
        parts = [self.kind]
        if self.kind in POINT_KINDS:
            parts.append(f"at ({self.x}, {self.y})")
        if self.text and self.kind in {"type_text", "press_key"}:
            parts.append(repr(self.text))
        if self.label:
            parts.append(f"on {self.label!r}")
        return " ".join(parts)
