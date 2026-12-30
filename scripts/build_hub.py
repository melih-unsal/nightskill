"""Write outputs/hub.json: the index of the learned apps that `nightskill hub` and `nightskill install` use.

It also writes the programs of every app again (its server, tests and runtime), so that they are this version's and the
same on every computer: tests/test_hub.py compares them. Run it after copying a new learning run into outputs/, and after a
change of the runtime or of the templates:

    python scripts/build_hub.py
"""

from __future__ import annotations

import json
import shutil
import tempfile
from pathlib import Path

import yaml

from nightskill.badge import write as write_badge
from nightskill.hub import INDEX, build_index, not_rebuilt, rebuilt

ROOT = Path(__file__).resolve().parent.parent

if __name__ == "__main__":
    apps = yaml.safe_load((ROOT / "config" / "apps.yaml").read_text())["apps"]
    for d in (ROOT / "outputs").iterdir():
        if (d / "mcp_server" / "tool_specs.json").exists():
            with tempfile.TemporaryDirectory() as tmp:
                new = rebuilt(d, Path(tmp) / d.name)
                for rel in not_rebuilt(d):
                    if (new / rel).is_file():
                        shutil.copyfile(new / rel, d / rel)
                    else:
                        print(f"{d.name}: {rel} is not a part of an app")
            write_badge(d)  # badge.json is what the live README badges of hub apps read
    index = build_index(ROOT / "outputs", apps)
    (ROOT / "outputs" / INDEX).write_text(json.dumps(index, indent=2) + "\n")
    for e in index["apps"]:
        print(f"{e['name']:<20} {len(e['tools']):>3} tools  {len(e['files']):>3} files")
