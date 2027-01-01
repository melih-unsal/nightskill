"""Where in the project does a request belong? Found from its words, without a model, in well under a second.

Claude Code spends its first steps on looking for the place. Here each function and class is a document, and the request is the
search (BM25): names count more than text, and what is written as `code` in the request counts most. Python is read with its
own parser, other languages by the lines that begin a definition. What was read is kept, so only changed files are read again.

It uses the standard library only, since the hook runs it (copilot_hook.py).
"""

import ast
import hashlib
import marshal
import math
import os
import re
import subprocess
import time
import warnings

CODE = (".py", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".vue", ".svelte", ".go", ".rs", ".java", ".kt", ".scala", ".rb", ".php", ".cs", ".c", ".h", ".cc", ".cpp", ".hpp", ".swift", ".dart", ".lua", ".ex", ".exs")
TEST = re.compile(r"(^|/)(tests?|__tests__|spec|testing|e2e)/|(^|/)(test_[^/]*|[^/]*[._-](test|spec)|[^/]*Tests?|conftest)\.\w+$")
ASIDE = re.compile(r"(^|/)(docs?|examples?|benchmarks?|vendor|third_party|node_modules|dist|build|migrations|\.[^/]+)/|\.min\.|\.d\.ts$")
BEGINS = re.compile(
    r"^(?P<in>[ \t]*)(?:(?:export|default|public|private|protected|internal|static|final|abstract|async|override|virtual|inline|extern|unsafe|open|sealed|data|pub(?:\([^)]*\))?)\s+)*"
    r"(?:(?:function\*?|func|fn|def|class|struct|enum|trait|interface|impl(?:<[^>]*>)?|type|object|module|record|fun)\s+(?:\([^)]*\)\s*)?(?P<a>[A-Za-z_$][\w$]*)"
    r"|(?:const|let|var)\s+(?P<b>[A-Za-z_$][\w$]*)\s*(?::[^=]+)?=\s*(?:async\s*)?(?:function|\([^)]*\)[^=]*=>|[\w$]+\s*=>)"
    r"|(?!(?:return|await|throw|new|else|case|yield|delete|goto|raise|echo|print)\b)(?:[\w$<>\[\],.?*&:]+\s+)+[*&]?(?P<c>[A-Za-z_$][\w$:]*)\s*\([^;]*$"
    r"|(?P<d>[a-z_$][\w$]*)\s*\([^;()]*\)\s*(?::\s*[^{;]+)?\{\s*$)")
NOT = {"if", "for", "while", "switch", "catch", "return", "else", "do", "try", "with", "new", "throw", "await", "elif", "match"}
COMMON = set("the and for with that this from when not are was were should would could can have has had will into one two all any its it's they them then than but also only same each more most other some such "
             "what which who how why where there here use used using fix fixes fixed bug issue please make add change changed changes now get set new old does did done instead because about after before between "
             "test tests code file files line lines case cases like being been our you your".split())
MOST = 6000  # files
LARGE = 400_000  # bytes of a file that nobody wrote by hand
PARTS = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])|\d+")


def words(text):
    """The words and the parts of names: get_userName is get_username, get, user and name. Endings are cut, since "parsing" is about parse."""
    out = []
    for w in re.findall(r"[A-Za-z_][A-Za-z_0-9]*", text):
        out.append(w.lower())
        parts = PARTS.findall(w)
        if len(parts) > 1:
            out += [p.lower() for p in parts if len(p) > 2]
    return [re.sub(r"(ing|ed|es|s)$", "", x) if len(x) > 5 else x for x in out]


def _count(text, name, path):
    n = {}
    for w in words(text):
        n[w] = n.get(w, 0) + 1
    for part, times in ((name, 4), (path, 2)):
        for w in words(part):
            n[w] = n.get(w, 0) + times
    return n


def units(path, text):
    """The functions and classes of a file: name, first line, last line, and its words with their number."""
    lines, out = text.split("\n"), []

    def add(name, a, b, upto=None):
        out.append((name, a, b, _count("\n".join(lines[a - 1:upto or b]), name, path)))

    if path.endswith(".py"):
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                tree = ast.parse(text)
        except (SyntaxError, ValueError, RecursionError):
            return out

        def walk(node, above):
            for x in ast.iter_child_nodes(node):
                if isinstance(x, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    add(above + x.name, min([x.lineno] + [d.lineno for d in x.decorator_list]), x.end_lineno)
                elif isinstance(x, ast.ClassDef):
                    add(above + x.name, x.lineno, x.end_lineno, x.lineno + 12)
                    walk(x, above + x.name + ".")
                elif isinstance(x, (ast.If, ast.Try, ast.With)):
                    walk(x, above)

        walk(tree, "")
        return out
    begins = []
    for n, line in enumerate(lines, 1):
        if len(line) < 400 and (m := BEGINS.match(line)) and (name := m["a"] or m["b"] or m["c"] or m["d"]) not in NOT:
            begins.append((n, len(m["in"].expandtabs(4)), name))
    for k, (n, deep, name) in enumerate(begins):
        after = next((m for m, d, _ in begins[k + 1:] if d <= deep), len(lines) + 1)
        add(name, n, min(after - 1, n + 400))
    return out


def files(root):
    out = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=root, capture_output=True, timeout=5).stdout.decode("utf-8", "replace").split("\0")
    return [f for f in out if f.endswith(CODE) and not ASIDE.search(f)][:MOST]


def index(root, folder, seconds=3.0):
    """What is known of each file, and whether it is all of them: {path: (time, size, units)}. Files that did not change are not read again."""
    kept = os.path.join(folder, "index", hashlib.sha256(root.encode()).hexdigest()[:24])
    try:
        with open(kept, "rb") as f:
            version, had = marshal.load(f)
        had = had if version == 1 else {}
    except (OSError, ValueError, EOFError, TypeError):
        had = {}
    until, now, changed, whole = time.time() + seconds, {}, False, True
    for path in files(root):
        try:
            at = os.stat(os.path.join(root, path))
        except OSError:
            continue
        old = had.get(path)
        if old and old[0] == at.st_mtime_ns and old[1] == at.st_size:
            now[path] = old
        elif time.time() > until:
            whole = False
        elif at.st_size <= LARGE:
            try:
                with open(os.path.join(root, path), encoding="utf-8", errors="replace") as f:
                    now[path], changed = (at.st_mtime_ns, at.st_size, units(path, f.read())), True
            except OSError:
                continue
    if changed or len(now) != len(had):
        os.makedirs(os.path.dirname(kept), exist_ok=True)
        new = f"{kept}.{os.getpid()}"
        with open(new, "wb") as f:
            marshal.dump((1, now), f)
        os.replace(new, kept)
    return now, whole


def rank(asked, known):
    """The units in the order of how well they fit the request: (points, path, name, first line, last line)."""
    wanted = {w for w in words(asked) if len(w) > 2 and w not in COMMON}
    code = {w for quoted in re.findall(r"`([^`\n]+)`", asked) for w in words(quoted)} | {w.lower() for w in re.findall(r"\b\w+_\w+\b|\b[a-z]+[A-Z]\w+\b|\b[A-Z][a-z]+[A-Z]\w+\b", asked)}
    every = [(path, u) for path, (_, _, us) in known.items() for u in us]
    if not every or not wanted:
        return []
    sizes = [sum(u[3].values()) for _, u in every]
    mean, n = sum(sizes) / len(sizes), len(every)
    there = {w: sum(w in u[3] for _, u in every) for w in wanted}
    worth = {w: (3 if w in code else 1) * math.log(1 + (n - c + 0.5) / (c + 0.5)) for w, c in there.items() if c}
    out = []
    for (path, u), size in zip(every, sizes):
        points = sum(v * u[3][w] * 2.2 / (u[3][w] + 0.3 + 0.9 * size / mean) for w, v in worth.items() if w in u[3])
        if points:
            out.append((points, path, u[0], u[1], u[2]))
    return sorted(out, key=lambda x: -x[0])


PLACES, SHOWN, CHARS = 5, 3, 7000  # places that are named, of which the code is shown, and its length at most


def hint(asked, root, folder, code=True, seconds=3.0):
    """What Claude is told with a request: where it probably belongs, and how the code looks there. Nothing when it is not about code here."""
    wanted = {w for w in words(asked) if len(w) > 2 and w not in COMMON}
    if len(wanted) < 3:
        return ""
    known, _ = index(root, folder, seconds)
    found = rank(asked, {k: v for k, v in known.items() if not TEST.search(k)})
    if not found or len(wanted & set(next(u[3] for u in known[found[0][1]][2] if u[1] == found[0][3]))) < 2:
        return ""
    picked = []  # a method says more than its class, and a place is named once
    for _, path, name, a, b in found:
        if not any(p == path and a <= y and x <= b for p, _, x, y in picked):
            picked.append((path, name, a, b))
        if len(picked) == PLACES:
            break
    stems = [os.path.splitext(os.path.basename(p))[0].strip("_") for p in dict.fromkeys(p for p, *_ in picked[:2])]
    tests = list(dict.fromkeys(x[1] for x in rank(asked, {k: v for k, v in known.items() if TEST.search(k)})))
    tests = [t for t in tests[:10] if any(s and s in os.path.basename(t) for s in stems)][:1] + tests[:2]
    out = ["Found in this project by the words of the request, without a model (nightskill). Probably the place, but check it:"]
    out += [f"- {path}:{a}-{b} {name}" for path, name, a, b in picked]
    if tests:
        out.append("Tests near it: " + ", ".join(dict.fromkeys(tests)))
    left = CHARS
    for path, _, a, b in picked[:SHOWN] if code else []:
        try:
            with open(os.path.join(root, path), encoding="utf-8", errors="replace") as f:
                lines = f.read().split("\n")[a - 1:b]
        except OSError:
            continue
        text = "\n".join(f"{n}\t{line}" for n, line in enumerate(lines, a))
        if len(text) > left:
            text = text[:left].rsplit("\n", 1)[0] + "\n(it goes on)"
        out.append(f"\n{path}\n{text}")
        left -= len(text)
        if left < 300:
            break
    return "\n".join(out)


PLACE = re.compile(r"^[-*\d. ]*`?([^\s`:]+\.\w+):(\d+)-(\d+)`?", re.M)
BRIEF = 16000  # characters of code that go along


def brief(said, root):
    """The code of the places that the small model named. What it wrote beside them is left out: it only says where to look, and the larger model decides."""
    top, left, out = os.path.realpath(root), BRIEF, []
    for path, a, b in PLACE.findall(said)[:8]:
        file = os.path.realpath(os.path.join(top, path))
        if not file.startswith(top + os.sep) or not os.path.isfile(file):
            continue
        a, b = max(1, int(a)), int(b)
        with open(file, encoding="utf-8", errors="replace") as f:
            lines = f.read().split("\n")[a - 1:min(b, a + 250)]
        text = "\n".join(f"{n}\t{line}" for n, line in enumerate(lines, a))
        if len(text) > left:
            break
        out.append(f"{path}\n{text}")
        left -= len(text)
    if not out:
        return ""
    return "\n\n".join(["Places in the code that probably belong to this request, found by a search beforehand (nightskill). They are as they are in the files now, so they need not be read again. There may be others.", *out])
