"""Checks that run in code, not only in the prompt, before every action."""

from __future__ import annotations

import os
from dataclasses import dataclass

from .actions import HUMAN_CHECK, RISKY_WORDS, Step

RUN = "run"          # safe to perform now
CONFIRM = "confirm"  # changes data; a person must say yes first
RETRY = "retry"      # malformed; tell the model why and ask again
STOP = "stop"        # a human check or a refusal; hand control back


@dataclass(frozen=True)
class Verdict:
    action: str
    reason: str = ""


def review(step: Step, width: int, height: int) -> Verdict:
    """Decide what happens to a step: run it, ask a person, retry, or stop."""
    problem = step.problem(width, height)
    if problem:
        return Verdict(RETRY, f"the last step was malformed: {problem}")

    text = " ".join([step.label, step.reason, step.text or ""])
    if HUMAN_CHECK.search(text):
        return Verdict(STOP, "human verification is on screen; the run ends here without clicking it")

    if step.risky or RISKY_WORDS.search(text):
        return Verdict(CONFIRM, "this step changes data or submits a form")

    return Verdict(RUN)


def stop_requested(stop_file: str | None) -> bool:
    """A stop file is the simplest kill switch: create it and the run ends after the current step."""
    return bool(stop_file) and os.path.exists(stop_file)
