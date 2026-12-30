"""What nightskill starts asks no server for anything of its own."""

from __future__ import annotations

import ast
from pathlib import Path

from nightskill.drivers.browser import QUIET_ARGS, window_launch_args

SOURCE = Path(__file__).resolve().parent.parent / "nightskill"


def test_every_browser_starts_without_the_form_questions_to_google() -> None:
    assert QUIET_ARGS[0].startswith("--autofill-server-url=http://127.0.0.1:")
    assert QUIET_ARGS[0] in window_launch_args()["args"]
    calls = [(f, ast.unparse(n)) for f in SOURCE.rglob("*.py") for n in ast.walk(ast.parse(f.read_text())) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Attribute) and ast.unparse(n.func).endswith(("chromium.launch", "chromium.launch_persistent_context"))]
    assert len(calls) >= 7
    for f, call in calls:  # (lite.py only looks whether a browser is there, and opens no page)
        assert f.name == "lite.py" or any(word in call for word in ("QUIET_ARGS", "**args", "window_launch_args")), f"{f.name}: {call}"
