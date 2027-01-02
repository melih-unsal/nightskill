"""Where in the project does a request belong? Found from its words, without a model, in well under a second.

Claude Code spends its first steps on looking for the place. Here each function and class is a document, and the request is the
search (BM25): names count more than text, and what is written as `code` in the request counts most. Python is read with its
own parser, other languages by the lines that begin a definition. What was read is kept, so only changed files are read again.

The memory is what changed before: the commits of the project and the requests of earlier sessions. A change whose words are like
those of the request speaks for the functions that it touched. So the place is found more often the longer a project goes on.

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


def _kept(root, folder, what):
    return os.path.join(folder, "index", hashlib.sha256(root.encode()).hexdigest()[:24] + ("." + what if what else ""))


def _load(file):
    try:
        with open(file, "rb") as f:
            version, data = marshal.load(f)
        return data if version == 1 else None
    except (OSError, ValueError, EOFError, TypeError):
        return None


def _store(file, data):
    os.makedirs(os.path.dirname(file), exist_ok=True)
    new = f"{file}.{os.getpid()}"
    with open(new, "wb") as f:
        marshal.dump((1, data), f)
    os.replace(new, file)


def index(root, folder, seconds=3.0):
    """What is known of each file, and whether it is all of them: {path: (time, size, units)}. Files that did not change are not read again."""
    kept = _kept(root, folder, "")
    had = _load(kept) or {}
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
        _store(kept, now)
    return now, whole


HUNK = re.compile(r"^@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@ ?(.*)")
DIFFS = "".join(f"*.{k} diff={v}\n" for v, ks in {"python": "py", "golang": "go", "rust": "rs", "java": "java", "kotlin": "kt", "ruby": "rb", "php": "php", "csharp": "cs", "cpp": "c h cc cpp hpp", "elixir": "ex exs"}.items() for k in ks.split())


def remember(root, folder, most=1500, seconds=60):
    """Reads the commits of the project for the memory: the words of each, and the files and functions that it touched. In the background."""
    def git(*a, **more):
        return subprocess.run(["git", "-c", f"core.attributesFile={diffs}", *a], cwd=root, capture_output=True, timeout=seconds, env={**os.environ, "GIT_NO_LAZY_FETCH": "1"}, **more).stdout.decode("utf-8", "replace")

    diffs, kept = os.path.join(folder, "gitattributes"), _kept(root, folder, "changes")
    os.makedirs(os.path.dirname(kept), exist_ok=True)
    with open(diffs, "w", encoding="utf-8") as f:
        f.write(DIFFS)
    head, had = git("rev-parse", "HEAD").strip(), _load(kept)
    if not head or (had and had[0] == head):
        return
    form = ["log", "--no-merges", "--no-renames", "--no-color", "--no-ext-diff", "-n", str(most), "--format=%x01%B%x02"]
    try:
        said = git(*form, "-p", "-U0")
    except subprocess.TimeoutExpired:
        said = ""
    out, files, touched = [], [], []
    for part in (said or git(*form, "--name-only")).split("\x01")[1:]:
        words_, _, rest = part.partition("\x02")
        files, touched, path = [], [], None
        for line in rest.split("\n"):
            if line.startswith(("--- a/", "+++ b/")) or (not said and line.strip()):
                path = line[6:].split("\t")[0] if said else line
                path = path if path.endswith(CODE) and not TEST.search(path) and not ASIDE.search(path) else None
                if path and path not in files:
                    files.append(path)
            elif path and (m := HUNK.match(line)) and (b := BEGINS.match(m[1])) and (name := b["a"] or b["b"] or b["c"] or b["d"]) and (path, name) not in touched:
                touched.append((path, name))
        if 0 < len(files) <= 8:  # a change of everything says nothing about one place
            out.append((_count(words_, "", ""), touched, files))
    _store(kept, [head, out])


def keep_asked(home, folder, rows):
    """What was asked in earlier sessions of a project, and the files that were changed for it: [(request, files)]."""
    good = [(said[:4000], [f for f in files if f.endswith(CODE) and not TEST.search(f) and not ASIDE.search(f)]) for said, files in rows]
    _store(_kept(home, folder, "asked"), [x for x in good if 0 < len(x[1]) <= 8])


def earlier(root, folder, home=""):
    """The memory: [words of a change, functions it touched, files it touched], from the commits and from what was asked in earlier sessions.

    home: the folder of the project when root is a worktree of it."""
    had = _load(_kept(root, folder, "changes"))
    return (had[1] if had else []) + [(_count(said, "", ""), [], files) for said, files in _load(_kept(home or root, folder, "asked")) or []]


NEAR, UNIT, FILE, OFTEN = 20, 1.0, 0.5, 0.05  # chosen on 224 past fixes of 12 projects, and tried on 441 of 15 others (scripts/bench/copilot_memory.py)


def recall(wanted, past):
    """What the memory says for each function and file: how much the earlier changes that touched it are like this request, from 0 to about 1."""
    unit, file, often = {}, {}, {}
    if not past or not wanted:
        return unit, file, often
    n, mean = len(past), sum(sum(d.values()) for d, _, _ in past) / len(past)
    worth = {w: math.log(1 + (n - c + 0.5) / (c + 0.5)) for w in wanted for c in [sum(w in d for d, _, _ in past)]}
    most, near = sum(worth.values()) * 2.2, []
    for k, (d, touched, _) in enumerate(past):
        size = sum(d.values())
        if like := sum(v * d[w] * 2.2 / (d[w] + 0.3 + 0.9 * size / mean) for w, v in worth.items() if w in d) / most:
            near.append((like, k))
        for u in touched:
            often[u] = often.get(u, 0) + 1 / len(touched)
    for like, k in sorted(near, reverse=True)[:NEAR]:
        for x, into in ((past[k][1], unit), (past[k][2], file)):
            for u in x:
                into[u] = into.get(u, 0) + like / math.sqrt(len(x))
    return unit, file, often


def rank(asked, known, past=()):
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
    if past and out:
        unit, file, often = recall(wanted, past)
        best = max(x[0] for x in out)
        out = [(p / best + UNIT * unit.get((path, k), 0) + FILE * file.get(path, 0) + OFTEN * math.log1p(often.get((path, k), 0)), path, name, a, b)
               for p, path, name, a, b in out for k in [name.rsplit(".", 1)[-1]]]
    return sorted(out, key=lambda x: -x[0])


PLACES, SHOWN, CHARS = 5, 3, 7000  # places that are named, of which the code is shown, and its length at most
SURE = 0.8  # the best place in another file has fewer points than this part of the first: then the right file is found in 89% of 1108 past changes, and in 70% otherwise (scripts/bench/copilot_sure.py)


def hint(asked, root, folder, code=True, seconds=3.0, home=""):
    """What Claude is told with a request: where it probably belongs, and how the code looks there. Nothing when it is not about code here."""
    wanted = {w for w in words(asked) if len(w) > 2 and w not in COMMON}
    if len(wanted) < 3:
        return ""
    known, _ = index(root, folder, seconds)
    found = rank(asked, {k: v for k, v in known.items() if not TEST.search(k)}, earlier(root, folder, home))
    if not found or len(wanted & set(next(u[3] for u in known[found[0][1]][2] if u[1] == found[0][3]))) < 2:
        return ""
    second = next((x[0] for x in found if x[1] != found[0][1]), 0)
    sure = second < SURE * found[0][0]
    picked = []  # a method says more than its class, and a place is named once
    for _, path, name, a, b in found:
        if not any(p == path and a <= y and x <= b for p, _, x, y in picked):
            picked.append((path, name, a, b))
        if len(picked) == PLACES:
            break
    stems = [os.path.splitext(os.path.basename(p))[0].strip("_") for p in dict.fromkeys(p for p, *_ in picked[:2])]
    tests = list(dict.fromkeys(x[1] for x in rank(asked, {k: v for k, v in known.items() if TEST.search(k)})))
    tests = [t for t in tests[:10] if any(s and s in os.path.basename(t) for s in stems)][:1] + tests[:2]
    out = ["Found in this project by the words of the request, without a model (nightskill). " + ("Probably the place, but check it:" if sure else "It is not sure, and may well be somewhere else:")]
    out += [f"- {path}:{a}-{b} {name}" for path, name, a, b in picked]
    if tests:
        out.append("Tests near it: " + ", ".join(dict.fromkeys(tests)))
    left = CHARS
    for path, _, a, b in picked[:SHOWN] if code and sure else []:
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
BRIEF = 8800  # characters of code that go along. Claude Code puts what a hook says into a file when it has more than 10,000, and reading that is a step


def places(said, root):
    """The places that a small model named: path, first and last line. Only what is a file of the project."""
    top, out = os.path.realpath(root), []
    for path, a, b in PLACE.findall(said)[:8]:
        file = os.path.realpath(os.path.join(top, path))
        if file.startswith(top + os.sep) and os.path.isfile(file) and int(a) <= int(b):
            out.append((path, max(1, int(a)), min(int(b), int(a) + 250)))
    return out


def agreed(answers, root):
    """What two searches of a small model say together: the places that both named, and those that only one named. On past fixes the first were right in 42 of 100,
    the second in 10 (docs/copilot.md). With one answer all of its places count."""
    found = [places(x, root) for x in answers if x]
    sure, unsure = found[0] if len(found) == 1 else [], []
    if len(found) > 1:
        def near(x, y):
            return x[0] == y[0] and x[1] <= y[2] and y[1] <= x[2]

        for one, other in (found[:2], found[1::-1]):
            for x in one:
                if any(near(x, y) for y in sure):
                    continue
                (sure if any(near(x, y) for y in other) else unsure).append(x)
    return sure, unsure


def brief(sure, unsure, root):
    """What Claude is told: the code of the sure places, and of the others only where they are. What the small model wrote beside them is left out: it only says where to look."""
    unsure = list(unsure)
    left, out, read = BRIEF, [], {}
    for path, a, b in sure:
        if path not in read:
            with open(os.path.join(root, path), encoding="utf-8", errors="replace") as f:
                read[path] = f.read()
        text = "\n".join(f"{n}\t{line}" for n, line in enumerate(read[path].split("\n")[a - 1:b], a))
        if len(text) > left:
            unsure.insert(0, (path, a, b))
            continue
        out.append(f"{path}\n{text}")
        left -= len(text)
    names = []
    for path, a, b in unsure:
        if path not in read:
            with open(os.path.join(root, path), encoding="utf-8", errors="replace") as f:
                read[path] = f.read()
        inside = [u[0] for u in units(path, read[path]) if u[1] <= b and a <= u[2]] if len(read[path]) < LARGE else []
        names.append(f"- {path}:{a}-{b} {', '.join(inside[:3])}".rstrip())
    if out:
        out.insert(0, "Places in the code that probably belong to this request, found by a search beforehand (nightskill). They are as they are in the files now, so they need not be read again. There may be others.")
    if names:
        out.append("\n".join(["Less certain, so only where they are (nightskill):", *names]))
    return "\n\n".join(out)


def inside(found, root, folder, most=9000):
    """What is in the files that hint() named: every function with its lines. For the second search, so that it sees what lies beside the place."""
    known, out = index(root, folder, 0.5)[0], []
    for path in list(dict.fromkeys(p for p, _, _ in PLACE.findall(found)))[:3]:
        line = f"{path}: " + ", ".join(f"{u[0]} {u[1]}-{u[2]}" for u in known.get(path, (0, 0, []))[2])
        out.append(line[:most])
        most -= len(out[-1])
        if most < 200:
            break
    return "\n".join(["What is in these files (name, lines):", *out]) if out else ""
