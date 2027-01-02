"""Does the finder of the copilot work for every kind of change, and does it know when it is right? Past changes of public projects, no model.

    python scripts/bench/copilot_sure.py CLONES      CLONES: a folder with git clones

Up to seven fixes, seven new features and seven other changes of each project, the newest. The code is taken as it was before, the memory has only
what was there by then, and the request is the message of the commit, or its first line only. Sure means: the best place in another file has fewer
points than copilot_find.SURE of the first place.
"""

from __future__ import annotations

import concurrent.futures as futures
import datetime
import json
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

import copilot_memory as M

from nightskill import copilot_find as F

NEW = re.compile(r"\b(feat|add|support|allow|new|implement|introduce|accept|expose)", re.I)
EACH = 7


def project(d: Path) -> list[dict[str, Any]]:
    with tempfile.TemporaryDirectory() as folder:
        F.remember(str(d), folder)
        past = (F._load(F._kept(str(d), folder, "changes")) or [None, []])[1]
    order = M.git(d, "log", "--no-merges", "--format=%H", "-n", "1500").decode().split()
    place = {h: n for n, h in enumerate(order)}
    kept = []
    for part in M.git(d, "log", "--no-merges", "--no-renames", "-n", "1500", "--name-only", "--format=%x01%H%x02").decode("utf-8", "replace").split("\x01")[1:]:
        commit, _, rest = part.partition("\x02")
        if 0 < len([x for x in rest.split("\n") if M.code(x)]) <= 8:
            kept.append(commit)
    if len(kept) != len(past):  # a clone without all of its contents
        return []
    had: dict[tuple[str, str], Any] = {}
    out: list[dict[str, Any]] = []
    count = {"fix": 0, "new": 0, "other": 0}
    for commit in order[:-1]:
        said = M.git(d, "log", "-1", "--format=%B", commit).decode("utf-8", "replace")
        first = said.split("\n")[0]
        kind = "fix" if M.FIX.search(first) else "new" if NEW.search(first) else "other"
        if count[kind] >= EACH or len(said.split()) < 4:
            continue
        changed = [x for x in M.git(d, "show", "--name-only", "--no-renames", "--format=", commit).decode("utf-8", "replace").split("\n") if M.code(x)]
        if not 1 <= len(changed) <= 4:
            continue
        known = M.before(d, commit, had)
        files, names = M.touched(d, commit, known)
        if not names:
            continue
        count[kind] += 1
        older = [p for h, p in zip(kept, past) if place[h] > place[commit]]
        for how, ask in (("whole", said), ("subject", first)):
            found = F.rank(ask, known, older)
            if not found or len({x for x in F.words(ask) if len(x) > 2 and x not in F.COMMON}) < 3:
                continue
            picked: list[tuple[str, str, int, int]] = []
            for _, path, name, a, b in found:
                if not any(p == path and a <= y and x <= b for p, _, x, y in picked):
                    picked.append((path, name, a, b))
                if len(picked) == 5:
                    break
            second = next((x[0] for x in found if x[1] != found[0][1]), 0)
            out.append({"project": d.name, "kind": kind, "how": how, "sure": second < F.SURE * found[0][0],
                        "file": bool(files & set(list(dict.fromkeys(x[1] for x in found))[:2])), "function": bool(names & {x[:2] for x in picked})})
    return out


def share(rows: list[dict[str, Any]]) -> dict[str, Any]:
    return {"changes": len(rows), "file in the first 2": round(sum(r["file"] for r in rows) / max(1, len(rows)), 3), "function in the first 5": round(sum(r["function"] for r in rows) / max(1, len(rows)), 3)}


def main() -> None:
    clones = [d for d in sorted(Path(sys.argv[1]).iterdir()) if (d / ".git").exists()]
    with futures.ProcessPoolExecutor() as pool:
        rows = [r for rs in pool.map(project, clones) for r in rs]
    print(json.dumps({"what": "The finder on past changes of every kind, without a model: is a file of the change among the first two that it names, and a function among the first five",
                      "date": str(datetime.date.today()),
                      "log": "scripts/bench/copilot_sure.py CLONES",
                      "projects": len({r["project"] for r in rows}),
                      "by kind": {how: {k: share([r for r in rows if r["how"] == how and r["kind"] == k]) for k in ("fix", "new", "other")} for how in ("whole", "subject")},
                      "by how sure": {how: {name: share([r for r in rows if r["how"] == how and r["sure"] == yes]) for name, yes in (("sure", True), ("not sure", False))} for how in ("whole", "subject")}}, indent=1))


if __name__ == "__main__":
    main()
