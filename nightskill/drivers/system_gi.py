"""PyGObject and pyatspi from the system, for a Python that does not have them (a conda env, a venv).

Linux distributions package the accessibility bindings (python3-gi, python3-pyatspi) for their own Python only.
When this Python is the same version, those packages work here too: their folder is added at the end of the
path, so a package of this environment always wins.
"""

from __future__ import annotations

import glob
import os
import re
import sys

SYSTEM_DIRS = ("/usr/lib/python3/dist-packages", "/usr/lib/python3.{minor}/site-packages",
               "/usr/lib64/python3.{minor}/site-packages", "/usr/local/lib/python3.{minor}/dist-packages")


def system_dirs(minor: int | None = None) -> list[str]:
    """System package folders with a PyGObject built for this Python version."""
    minor = sys.version_info.minor if minor is None else minor
    out = []
    for d in SYSTEM_DIRS:
        d = d.format(minor=minor)
        if glob.glob(f"{d}/gi/_gi.cpython-3{minor}-*.so") or glob.glob(f"{d}/gi/_gi.abi3*.so"):
            out.append(d)
    return out


def system_python(minor: int | None = None) -> tuple[int, str] | None:
    """(minor version, path) of the Python that the system's PyGObject was built for, when that is another one."""
    mine = sys.version_info[1] if minor is None else minor
    for d in SYSTEM_DIRS:
        for so in sorted(glob.glob(d.replace("{minor}", "*") + "/gi/_gi.cpython-3*.so"), reverse=True):
            built = int(re.search(r"_gi\.cpython-3(\d+)", so)[1])
            path = f"/usr/bin/python3.{built}"
            if built != mine and os.path.exists(path):
                return built, path
    return None


def ensure_pyatspi() -> None:
    """Imports pyatspi, from the system's packages when this environment has none. Raises ImportError."""
    try:
        import pyatspi  # noqa: F401
        return
    except ImportError:
        pass
    for name in [m for m in sys.modules if m == "gi" or m.startswith(("gi.", "pyatspi"))]:
        del sys.modules[name]  # a half-imported gi from a version that did not match
    for d in system_dirs():
        if d not in sys.path:
            sys.path.append(d)
    import pyatspi  # noqa: F401,F811
