"""pytest plugin for the generated test suites: prints a marker line when a test starts.

`run_pytest` loads it with `-p` and reads the markers while pytest runs, so the live view can
say which tool is being tested each time a test restarts the app.
"""

from __future__ import annotations

MARKER = "NSTEST "


def pytest_runtest_logstart(nodeid: str, location: object) -> None:  # noqa: ARG001
    print(f"\n{MARKER}{nodeid.rsplit('::', 1)[-1]}", flush=True)
