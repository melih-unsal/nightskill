"""How often does the finder of the copilot name the right place, and does its memory help? Past fixes of public projects, no model.

    python scripts/bench/copilot_memory.py CLONES [project ...]      CLONES: a folder with git clones

For each fix in the history of a project the code is taken as it was before, and the message of the commit is the request. The memory
has only the commits that were there by then. Counted: is a file of the fix among the first two that are named, and a function of it
among the first five? Then the same with a memory of 0, 10, 30, 100, 300 and all earlier changes.
"""

from __future__ import annotations

import concurrent.futures as futures
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from nightskill import copilot_find as F

FIX = re.compile(r"\b(fix|bug|crash|error|wrong|incorrect|regress|handle|raise|fail)", re.I)
SIZES = (0, 10, 30, 100, 300, 1500)
LAST = 40  # fixes of each project, the newest


def git(d: Path, *a: str, text: str | None = None) -> bytes:
    return subprocess.run(["git", "-C", str(d), *a], input=text.encode() if text else None, capture_output=True).stdout


def code(path: str) -> bool:
    return path.endswith(F.CODE) and not F.TEST.search(path) and not F.ASIDE.search(path)


def before(d: Path, commit: str, had: dict[tuple[str, str], Any]) -> dict[str, Any]:
    """The functions of each file as the finder knows them, before this commit. had: what was read already, by the id of its content."""
    rows = [x.split(None, 3) for x in git(d, "ls-tree", "-r", f"{commit}^").decode("utf-8", "replace").split("\n") if x]
    files = {r[3]: r[2] for r in rows if len(r) == 4 and r[1] == "blob" and code(r[3])}
    for path, blob in files.items():
        if (path, blob) not in had:
            text = git(d, "cat-file", "blob", blob).decode("utf-8", "replace")
            had[path, blob] = F.units(path, text) if len(text) < F.LARGE else []
    return {p: (0, 0, had[p, b]) for p, b in files.items()}


def touched(d: Path, commit: str, known: dict[str, Any]) -> tuple[set[str], set[tuple[str, str]]]:
    """The files that the fix changed, and the smallest functions around its lines."""
    files, names, path = set(), set(), ""
    for line in git(d, "show", "-U0", "--no-renames", "--format=", commit).decode("utf-8", "replace").split("\n"):
        if line.startswith("--- "):
            path = line[6:] if line[6:] in known else ""
            files |= {path} - {""}
        elif path and (m := re.match(r"@@ -(\d+)(?:,(\d+))? ", line)):
            a = int(m[1])
            b = a + max(1, int(m[2] or 1)) - 1
            around = [(y - x, name) for name, x, y, _ in known[path][2] if x <= b and a <= y]
            if around:
                names.add((path, min(around)[1]))
    return files, names


def project(d: Path) -> list[dict[str, Any]]:
    with tempfile.TemporaryDirectory() as folder:
        F.remember(str(d), folder)
        past = F._load(F._kept(str(d), folder, "changes"))[1]
    order = git(d, "log", "--no-merges", "--format=%H", "-n", "1500").decode().split()
    place = {h: n for n, h in enumerate(order)}
    kept = []  # the commits that the memory has, in its order
    for part in git(d, "log", "--no-merges", "--no-renames", "-n", "1500", "--name-only", "--format=%x01%H%x02").decode("utf-8", "replace").split("\x01")[1:]:
        commit, _, rest = part.partition("\x02")
        if 0 < len([x for x in rest.split("\n") if code(x)]) <= 8:
            kept.append(commit)
    if len(kept) != len(past):  # a clone without all of its contents
        return []
    had: dict[tuple[str, str], Any] = {}
    out: list[dict[str, Any]] = []
    for commit in order[:-1]:
        said = git(d, "log", "-1", "--format=%B", commit).decode("utf-8", "replace")
        changed = [x for x in git(d, "show", "--name-only", "--no-renames", "--format=", commit).decode("utf-8", "replace").split("\n") if code(x)]
        if not FIX.search(said.split("\n")[0]) or not 1 <= len(changed) <= 4 or len(said.split()) < 4:
            continue
        known = before(d, commit, had)
        files, names = touched(d, commit, known)
        if not names:
            continue
        older = [p for h, p in zip(kept, past) if place[h] > place[commit]]
        row: dict[str, Any] = {"project": d.name, "commit": commit[:10], "earlier": len(older)}
        for size in SIZES:
            picked: list[tuple[str, str, int, int]] = []
            found = F.rank(said, known, older[:size])
            for _, path, name, a, b in found:
                if not any(p == path and a <= y and x <= b for p, _, x, y in picked):
                    picked.append((path, name, a, b))
                if len(picked) == 5:
                    break
            row[str(size)] = [bool(files & set(list(dict.fromkeys(x[1] for x in found))[:2])), bool(names & {x[:2] for x in picked})]
        out.append(row)
        if len(out) == LAST:
            break
    return out


def main() -> None:
    clones = [d for d in sorted(Path(sys.argv[1]).iterdir()) if (d / ".git").exists() and (not sys.argv[2:] or d.name in sys.argv[2:])]
    with futures.ProcessPoolExecutor() as pool:
        rows = [r for rs in pool.map(project, clones) for r in rs]
    print(json.dumps({"fixes": len(rows), "projects": len({r["project"] for r in rows}), "memory": {
        size: {"file in the first 2": round(sum(r[str(size)][0] for r in rows) / len(rows), 3), "function in the first 5": round(sum(r[str(size)][1] for r in rows) / len(rows), 3)}
        for size in SIZES}, "rows": rows}))


if __name__ == "__main__":
    main()
