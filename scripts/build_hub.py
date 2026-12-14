"""Write outputs/hub.json: the index of the learned apps that `nightskill hub` and `nightskill install` use.

Run it after copying a new learning run into outputs/:

    python scripts/build_hub.py
"""

from __future__ import annotations

import json
from pathlib import Path

import yaml

from nightskill.hub import INDEX, build_index

ROOT = Path(__file__).resolve().parent.parent

if __name__ == "__main__":
    apps = yaml.safe_load((ROOT / "config" / "apps.yaml").read_text())["apps"]
    index = build_index(ROOT / "outputs", apps)
    (ROOT / "outputs" / INDEX).write_text(json.dumps(index, indent=2) + "\n")
    for e in index["apps"]:
        print(f"{e['name']:<20} {len(e['tools']):>3} tools  {len(e['files']):>3} files")
