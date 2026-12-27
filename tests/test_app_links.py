"""The download links in the docs are the ones of the app's version."""

from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).parent.parent


def test_every_link_to_a_package_names_the_version_of_the_app() -> None:
    version = json.loads((ROOT / "studio/desktop/package.json").read_text())["version"]
    page = (ROOT / "docs/app.md").read_text(encoding="utf-8")
    named = re.findall(r"app-v(\d+\.\d+\.\d+)|nightskill-(\d+\.\d+\.\d+)-", page)
    assert len(named) >= 11 and {a or b for a, b in named} == {version}
