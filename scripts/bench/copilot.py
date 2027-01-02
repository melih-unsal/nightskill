"""Does nightskill make Claude Code cheaper on work that does not repeat? Real bug fixes of public projects.

    python scripts/bench/copilot.py WORK tasks dev|test         clone, install, and take the newest fixes whose tests prove something
    python scripts/bench/copilot.py WORK history dev|test       the older fixes of each project, done by Claude Code alone: what nightskill learns from
    python scripts/bench/copilot.py WORK learn dev|test         nightskill learns from those sessions, and nothing else
    python scripts/bench/copilot.py WORK run ARM dev|test N     the newer fixes, N times: plain, rtk, nightskill
    python scripts/bench/copilot.py WORK count dev|test OUT     the numbers of all runs

Nobody picks the tasks: in each project they are the newest commits that fix something in one to four files and come with
tests that fail before and pass after. Claude gets the words of the commit and not its tests. Those decide afterwards.
Claude Code runs as it comes, with all of its tools, on the login of this computer.
"""

from __future__ import annotations

import concurrent.futures as futures
import contextlib
import json
import math
import os
import random
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Any

MODEL = os.environ.get("BENCH_MODEL", "claude-haiku-5-5")


def name_of(repo: str) -> str:
    return repo.split("/")[1]


# repository: folder of the code, packages its tests need
DEV = {
    "lark-parser/lark": ("", ["pytest", "regex", "js2py", "interegular", "atomicwrites"]),
    "marshmallow-code/marshmallow": ("src", ["pytest", "simplejson"]),
    "pallets/click": ("src", ["pytest"]),
    "Textualize/rich": ("", ["pytest", "attrs"]),
    "python-attrs/attrs": ("src", ["pytest", "hypothesis", "cloudpickle"]),
    "pallets/werkzeug": ("src", ["pytest", "ephemeral-port-reserve", "cryptography", "watchdog", "pytest-timeout"]),
}
TEST = {
    "networkx/networkx": ("", ["pytest", "numpy", "scipy"]),
    "pylint-dev/astroid": ("", ["pytest", "attrs", "numpy", "python-dateutil", "six"]),
    "PyCQA/isort": ("", ["pytest", "pytest-mock", "hypothesis", "hypothesmith", "black", "natsort", "libcst", "pylama", "colorama", "tomli"]),
    "python-poetry/poetry-core": ("src", ["pytest", "pytest-mock", "build", "setuptools", "tomli-w", "trove-classifiers", "virtualenv", "jsonschema"]),
    "simonw/sqlite-utils": ("", ["pytest", "hypothesis", "black", "cogapp"]),
    "pypa/packaging": ("src", ["pytest", "pretend", "hypothesis", "tomli_w"]),
}
# projects that nobody looked at while nightskill was developed
HELD = {
    "pallets/jinja": ("src", ["pytest", "trio"]),
    "pygments/pygments": ("", ["pytest", "pytest-randomly", "wcag-contrast-ratio"]),
    "encode/starlette": ("", ["pytest", "httpx", "anyio", "trio", "itsdangerous", "python-multipart", "pyyaml", "jinja2", "typing_extensions"]),
    "pypa/virtualenv": ("src", ["pytest", "pytest-mock", "flaky", "pytest-env", "pytest-freezer", "setuptools", "time-machine", "pytest-timeout"]),
    "hynek/structlog": ("src", ["pytest", "pytest-asyncio", "freezegun", "pretend", "simplejson", "twisted", "rich", "better-exceptions"]),
    "andialbrecht/sqlparse": ("", ["pytest"]),
    "python-jsonschema/jsonschema": ("", ["pytest", "pyrsistent", "jsonschema-specifications", "referencing", "rpds-py"]),
    "scrapy/scrapy": ("", ["pytest", "testfixtures", "pytest-twisted", "sybil", "uvloop", "attrs", "pexpect", "pyftpdlib"]),
    "aio-libs/yarl": ("", ["pytest", "pytest-cov", "hypothesis", "idna", "multidict", "propcache"]),
    "Python-Markdown/markdown": ("", ["pytest", "pyyaml", "pygments"]),
    "tox-dev/tox": ("src", ["pytest", "pytest-mock", "pytest-xdist", "devpi-process", "flaky", "re-assert", "time-machine", "distlib"]),
    "pylint-dev/pylint": ("", ["pytest", "pytest-benchmark", "gitpython", "requests", "typing_extensions"]),
    "pallets/flask": ("src", ["pytest", "asgiref", "python-dotenv"]),
    "pypa/build": ("src", ["pytest", "pytest-mock", "pytest-rerunfailures", "filelock", "setuptools", "wheel", "virtualenv"]),
    "python-poetry/tomlkit": ("", ["pytest", "pyyaml"]),
    "Delgan/loguru": ("", ["pytest", "freezegun", "colorama"]),
    "beetbox/beets": ("", ["pytest", "mock", "responses", "flask", "requests-mock", "rarfile", "pylast", "beautifulsoup4"]),
    "fsspec/filesystem_spec": ("", ["pytest", "pytest-asyncio", "pytest-mock", "aiohttp", "requests", "numpy", "cloudpickle"]),
    "PyCQA/bandit": ("", ["pytest", "testtools", "fixtures", "stestr", "gitpython", "beautifulsoup4", "jinja2", "sarif-om", "jschema-to-python", "setuptools"]),
    "mahmoud/boltons": ("", ["pytest"]),
    "pydantic/pydantic-settings": ("", ["pytest", "pytest-mock", "pytest-examples", "pyyaml", "typing_extensions"]),
}
# the third measurement: again projects that nobody looked at
LAST = {
    "pytest-dev/pytest": ("src", ["attrs", "hypothesis", "xmlschema", "pygments", "argcomplete", "requests", "mock"]),
    "urllib3/urllib3": ("src", ["pytest", "pytest-timeout", "pytest-socket", "trustme", "cryptography", "idna", "PySocks", "h2", "httpx", "hypercorn", "quart", "quart-trio", "trio", "anyio"]),
    "agronholm/anyio": ("src", ["pytest", "pytest-timeout", "trio", "hypothesis", "psutil", "exceptiongroup", "trustme", "truststore", "pytest-mock", "blockbuster"]),
    "Kludex/uvicorn": ("", ["pytest", "pytest-mock", "pytest-xdist", "httpx", "websockets", "wsproto", "h11", "httptools", "trustme", "cryptography", "a2wsgi", "watchfiles", "pyyaml", "python-dotenv", "typing_extensions"]),
    "psf/black": ("src", ["pytest", "parameterized", "aiohttp", "colorama", "coverage", "pytest-xdist"]),
    "conan-io/conan": ("", ["pytest", "webtest", "bottle", "parameterized", "mock", "PyJWT", "pluginbase", "docker", "setuptools"]),
    "simonw/datasette": ("", ["pytest", "pytest-asyncio", "pytest-xdist", "beautifulsoup4", "black", "blacken-docs", "trustme", "cogapp", "multipart"]),
    "simonw/llm": ("", ["pytest", "pytest-httpx", "pytest-asyncio", "pytest-recording", "numpy", "cogapp", "syrupy", "llm-echo", "pytest-httpx2", "httpx2"]),
    "pypa/pipx": ("src", ["pytest", "pytest-timeout", "flit_core", "pypiserver", "pytest-mock", "pytest-subprocess"]),
    "celery/kombu": ("", ["pytest", "pytest-freezer", "hypothesis", "Pyro4", "pytz", "pytest-sugar", "msgpack", "redis", "pyyaml", "boto3", "pycurl", "sqlalchemy"]),
    "marshmallow-code/webargs": ("src", ["pytest", "pytest-asyncio", "webtest", "webtest-aiohttp", "pytest-aiohttp", "flask", "django", "bottle", "tornado", "pyramid", "falcon", "aiohttp"]),
    "pdm-project/pdm": ("src", ["pytest", "pytest-mock", "pytest-httpx", "pytest-httpserver", "pytest-xdist", "pytest-rerunfailures"]),
    "sanic-org/sanic": ("", ["pytest", "sanic-testing", "pytest-sanic", "beautifulsoup4", "uvicorn", "pytest-benchmark", "chardet", "cryptography", "types-ujson"]),
    "nedbat/coveragepy": ("", ["pytest", "flaky", "hypothesis", "pytest-xdist"]),
    "jazzband/pip-tools": ("", ["pytest", "pytest-rerunfailures", "pytest-xdist", "flit_core", "poetry_core", "tomli-w", "setuptools", "wheel", "build"]),
    "pypa/twine": ("", ["pytest", "pretend", "pytest-socket", "pytest-rerunfailures", "jaraco.envs", "munch", "portend", "pytest-services", "build", "pypiserver"]),
    "redis/redis-py": ("", ["pytest", "pytest-asyncio", "mock", "pytest-timeout", "numpy", "cachetools", "PyJWT"]),
    "falconry/falcon": ("", ["pytest", "pytest-asyncio", "pyyaml", "requests", "httpx", "uvicorn", "websockets", "msgpack", "mujson", "ujson", "jsonschema", "testtools", "aiofiles", "cbor2"]),
    "sphinx-doc/sphinx": ("", ["pytest", "pytest-xdist", "defusedxml", "cython", "setuptools", "typing_extensions"]),
    "Textualize/textual": ("src", ["pytest", "pytest-asyncio", "pytest-aiohttp", "pytest-textual-snapshot", "httpx"]),
    "python-trio/trio": ("src", ["pytest", "trustme", "pyopenssl", "jedi", "astor", "async_generator"]),
    "python-attrs/cattrs": ("src", ["pytest", "msgspec", "orjson", "ujson", "attrs", "hypothesis", "immutables", "typing_extensions", "pytest-xdist", "pytest-benchmark"]),
    "fastapi/typer": ("", ["pytest", "pytest-xdist", "pytest-sugar", "coverage", "shellingham", "rich"]),
    "modelcontextprotocol/python-sdk": ("src", ["pytest", "pytest-xdist", "blockbuster", "pytest-examples", "trio", "inline-snapshot", "dirty-equals", "pillow", "pytest-pretty", "logfire", "opentelemetry-sdk", "coverage"]),
    "pre-commit/pre-commit": ("", ["pytest", "covdefaults", "coverage", "distlib", "pytest-env", "re-assert"]),
    "pypa/cibuildwheel": ("", ["pytest", "pytest-timeout", "pytest-xdist", "filelock", "jinja2", "tomli_w", "validate-pyproject", "setuptools", "pytest-rerunfailures", "xdoctest"]),
}
# the fourth: again projects that nobody looked at. The first ten in this order that qualify are taken
FINAL = {
    "psf/requests": ("src", ["pytest", "pytest-httpbin", "httpbin", "pytest-mock", "trustme", "PySocks"]),
    "pyparsing/pyparsing": ("", ["pytest", "railroad-diagrams", "jinja2", "matplotlib"]),
    "cookiecutter/cookiecutter": ("", ["pytest", "pytest-mock", "freezegun"]),
    "copier-org/copier": ("", ["pytest", "pytest-xdist", "pexpect", "poethepoet", "pytest-gitconfig"]),
    "wntrblm/nox": ("", ["pytest", "flask", "myst-parser", "py", "virtualenv", "uv", "pytest-xdist"]),
    "mkdocs/mkdocs": ("", ["pytest", "babel", "setuptools"]),
    "lepture/mistune": ("src", ["pytest"]),
    "executablebooks/markdown-it-py": ("", ["pytest", "pytest-regressions", "linkify-it-py", "mdit-py-plugins", "requests"]),
    "PyCQA/flake8": ("src", ["pytest"]),
    "PyCQA/pycodestyle": ("", ["pytest"]),
    "asottile/pyupgrade": ("", ["pytest", "covdefaults"]),
    "benoitc/gunicorn": ("", ["pytest", "pytest-asyncio", "h2", "gevent", "eventlet", "tornado", "uvloop", "httpx"]),
    "Pylons/waitress": ("src", ["pytest"]),
    "cherrypy/cheroot": ("", ["pytest", "jaraco.text", "portend", "pyopenssl", "requests", "requests-toolbelt", "requests-unixsocket", "trustme", "pypytools", "pytest-mock", "pytest-rerunfailures", "pytest-watch"]),
    "tornadoweb/tornado": ("", ["pytest"]),
    "ipython/traitlets": ("", ["pytest", "pytest-mock", "argcomplete"]),
    "pytest-dev/pytest-asyncio": ("", ["pytest", "hypothesis"]),
    "pytest-dev/pytest-django": ("", ["pytest", "django", "django-configurations"]),
    "py-pdf/pypdf": ("", ["pytest", "pillow", "cryptography", "pyyaml", "fpdf2", "pytest-socket", "pytest-timeout"]),
    "hgrecco/pint": ("", ["pytest", "pytest-subtests", "pytest-benchmark", "numpy"]),
    "python-babel/babel": ("", ["pytest", "freezegun", "pytz", "backports.zoneinfo;python_version<'3.9'"]),
    "encode/django-rest-framework": ("", ["pytest", "pytest-django", "django", "pytz", "markdown", "pyyaml", "inflection", "uritemplate"]),
    "getpelican/pelican": ("", ["pytest", "pytest-sugar", "pytest-xdist", "markdown", "lxml", "typogrify", "beautifulsoup4"]),
    "mwouts/jupytext": ("src", ["pytest", "nbconvert", "ipykernel", "gitpython", "pytest-xdist"]),
    "pypa/setuptools": ("", ["pytest", "pytest-xdist", "pytest-home", "pytest-subprocess", "jaraco.path", "jaraco.envs", "jaraco.test", "build", "virtualenv", "wheel", "filelock", "ini2toml", "tomli-w"]),
    "sqlfluff/sqlfluff": ("src", ["pytest", "pytest-xdist", "hypothesis"]),
    "scrapy/parsel": ("", ["pytest", "sybil", "psutil"]),
    "scrapinghub/dateparser": ("", ["pytest", "parameterized", "fasttext", "langdetect", "gitpython"]),
    "jd/tenacity": ("", ["pytest", "tornado", "trio", "typeguard"]),
    "mkdocstrings/griffe": ("src", ["pytest", "pytest-randomly", "jsonschema", "mkdocstrings"]),
}
# new features in place of fixes, in projects of the third and the fourth measurement: what nightskill learned there from older fixes is what it has
FEATURE = {k: v for k, v in (LAST | FINAL).items() if name_of(k) in ("anyio", "black", "conan", "datasette", "kombu", "pdm", "pipx", "pytest", "redis-py", "tomlkit", "urllib3", "uvicorn", "virtualenv", "pyparsing", "nox", "mistune", "markdown-it-py", "pelican", "parsel", "dateparser", "tenacity")}
# TypeScript and JavaScript, fixes and features. Those that qualify are taken
TS: dict[str, tuple[str, list[str]]] = {f"{k}": ("", []) for k in ("unjs/unstorage", "pmndrs/jotai", "h3js/h3", "honojs/hono", "toss/es-toolkit", "axios/axios", "cheeriojs/cheerio", "rolldown/tsdown")}
SETS = {"dev": DEV, "test": TEST, "held": HELD, "last": LAST, "final": FINAL, "feature": FEATURE, "ts": TS}
HISTORY, NEW = 3, {"dev": 2, "test": 4, "held": 3, "last": 2, "final": 2, "feature": 1, "ts": 2}  # fixes of each project: older ones to learn from, and newer ones to measure


def sh(*args: str, d: Path, env: dict[str, str] | None = None, timeout: float = 300, text: str | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(args, cwd=d, env=env, input=text, capture_output=True, text=True, errors="replace", timeout=timeout)


def code_of(repo: str) -> tuple[str, list[str]]:
    return (DEV | TEST | HELD | LAST | FINAL | TS)[repo]


def env_of(work: Path, repo: str, d: Path) -> dict[str, str]:
    """The environment of this computer, without keys and without what a cloud session switches on or off in Claude Code."""
    cloud = r"^CLAUDE_CODE_(ARTIFACT|REMOTE|JIT|CHILD|SESSION_ATTENDED|UPLOADS|BG_TASKS|MESSAGING|REQUIRED_PLUGINS|DEBUG|ADDITIONAL)|^CLAUDE_(AUTO|AFTER|EFFORT)|^CLAUDECODE$|^ENABLE_"
    env = {k: v for k, v in os.environ.items() if not re.search(r"API_KEY|^GH_|^GITHUB|^PYTHON|^NIGHTSKILL", k) and not re.search(cloud, k)}
    code = d / code_of(repo)[0]
    (d.parent / "tmp").mkdir(exist_ok=True)
    return env | {"PATH": f"{work}/venv/{name_of(repo)}/{'node_modules/.bin' if repo in TS else 'bin'}:{env['PATH']}", "PYTHONPATH": str(code), "PYTHONDONTWRITEBYTECODE": "1", "TMPDIR": str(d.parent / "tmp"), "RTK_TELEMETRY_DISABLED": "1"}


def prepare(work: Path, repo: str) -> Path:
    src, venv = work / "src" / name_of(repo), work / "venv" / name_of(repo)
    if not src.exists():
        subprocess.run(["git", "clone", "-q", "--shallow-since=2026-04-01", f"https://github.com/{repo}", str(src)], check=True)
    if repo in TS:
        if not venv.exists():  # the packages only, without the code of the project
            subprocess.run(["git", "clone", "-q", str(src), str(venv)], check=True)
            how = next((a for f, a in {"pnpm-lock.yaml": ["corepack", "pnpm", "install", "--frozen-lockfile", "--config.engine-strict=false"], "yarn.lock": ["corepack", "yarn", "install", "--immutable"], "package-lock.json": ["npm", "ci"]}.items() if (venv / f).exists()), ["npm", "install"])
            subprocess.run(how, cwd=venv, check=True, capture_output=True, timeout=300, env=env_of(work, repo, venv) | {"CI": "1", "COREPACK_ENABLE_DOWNLOAD_PROMPT": "0", "COREPACK_ENABLE_STRICT": "0"})
            for f in sh("git", "ls-files", d=venv).stdout.split("\n"):
                if f and not f.endswith("package.json"):
                    (venv / f).unlink(missing_ok=True)
            shutil.rmtree(venv / ".git")
        return src
    if not venv.exists():
        subprocess.run(["uv", "venv", "-q", "--seed", "--python", "3.12" if repo in LAST | FINAL else "3", str(venv)], check=True)
        subprocess.run(["uv", "pip", "install", "-q", "--python", str(venv / "bin/python"), str(src), *code_of(repo)[1]], check=True)
    for site in venv.glob("lib/python*/site-packages"):  # the project itself runs from the checkout. What was installed has the fixes in it
        for f in (src / code_of(repo)[0]).glob("*/**/*.py"):
            if "version" not in f.name:
                (site / f.relative_to(src / code_of(repo)[0])).unlink(missing_ok=True)
    return src


# A run sees only its own programs, has a temp folder of its own, and what it installs is gone afterwards. The fixes, the other runs and
# what was learned are not there for it. Needs root.
ALONE = """set -e
mkdir -p "$1/up" "$1/wk"
mount -t overlay overlay -o "lowerdir=$2/venv/$3,upperdir=$1/up,workdir=$1/wk" "$2/venv/$3"
for x in "$2"/*/; do case "$x" in */w/|*/venv/|*/code*/) ;; *) mount -t tmpfs tmpfs "$x";; esac; done
mount -t tmpfs tmpfs /tmp
shift 3
exec "$@"
"""


def checkout(work: Path, repo: str, commit: str, d: Path, tests: list[str] | None = None) -> Path:
    """The project as it was before the commit, with the history up to there and nothing that came later."""
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    src = work / "src" / name_of(repo)
    parent = sh("git", "rev-parse", f"{commit}~1", d=src).stdout.strip()
    for a in (["init", "-q", "-b", "main"], ["fetch", "-q", "--no-tags", "--update-shallow", f"file://{src}", parent], ["reset", "-q", "--hard", parent]):
        subprocess.run(["git", *a], cwd=d, check=True, capture_output=True)
    (d / ".git/FETCH_HEAD").unlink(missing_ok=True)
    if repo in TS:
        with (d / ".git/info/exclude").open("a") as f:
            f.write("node_modules\n")
        for f in (work / "venv" / name_of(repo)).glob("**/node_modules"):
            at = d / f.relative_to(work / "venv" / name_of(repo))
            if "node_modules" not in f.parent.relative_to(work / "venv" / name_of(repo)).parts and at.parent.is_dir():
                at.symlink_to(f)
    for f in (work / "venv" / name_of(repo)).glob("lib/python*/site-packages/**/*version*.py"):  # a build writes the version into a file that git ignores
        mine = d / code_of(repo)[0] / f.relative_to(next(x for x in f.parents if x.name == "site-packages"))
        if mine.parent.is_dir() and not mine.exists() and not sh("git", "check-ignore", "-q", str(mine), d=d).returncode:
            shutil.copy(f, mine)
    if tests:
        put_tests(work, repo, commit, d)
    return d


def put_tests(work: Path, repo: str, commit: str, d: Path) -> None:
    src = work / "src" / name_of(repo)
    for f in sh("git", "show", "--name-only", "--format=", commit, d=src).stdout.split("\n"):
        if re.search(r"(^|/)tests?/|(^|/)test_[^/]*\.py$" if repo not in TS else TS_TEST, f):
            got = subprocess.run(["git", "show", f"{commit}:{f}"], cwd=src, capture_output=True)
            if got.returncode == 0:
                (d / f).parent.mkdir(parents=True, exist_ok=True)
                (d / f).write_bytes(got.stdout)


def results(work: Path, repo: str, d: Path, tests: list[str]) -> dict[str, bool]:
    """Each test of these files: did it pass?"""
    out = d.parent / "junit.xml"
    out.unlink(missing_ok=True)
    if repo in TS:
        with contextlib.suppress(subprocess.TimeoutExpired, ValueError, OSError):
            sh("vitest", "run", "--reporter=json", f"--outputFile={out}", *tests, d=d, env=env_of(work, repo, d) | {"CI": "1"}, timeout=240)
            return {f"{Path(f['name']).relative_to(d)}::{x['fullName']}": x["status"] == "passed" for f in json.loads(out.read_text())["testResults"] for x in f["assertionResults"] if x["status"] in ("passed", "failed")}
        return {}
    try:
        sh("python", "-m", "pytest", "-q", "-p", "no:cacheprovider", f"--junitxml={out}", *tests, d=d, env=env_of(work, repo, d), timeout=240)
    except subprocess.TimeoutExpired:
        return {}
    if not out.exists():
        return {}
    import xml.etree.ElementTree as ET

    return {f"{c.get('classname')}::{c.get('name')}": not any(x.tag in ("failure", "error") for x in c) for c in ET.parse(out).iter("testcase")}


def words(src: Path, commit: str) -> str:
    """The message of the commit as a request: without trailers and numbers of pull requests."""
    m = sh("git", "log", "-1", "--format=%B", commit, d=src).stdout.strip()
    m = re.sub(r"\n---------[\s\S]*$|^(Co-authored-by|Signed-off-by|Assisted-by|Reviewed-by|Closes|Fixes|Refs?)\b.*$", "", m, flags=re.M | re.I)
    m = re.sub(r"\s*\(?#\d+\)?|https?://\S+", "", m)
    subject, *rest = m.split("\n")  # a squashed commit lists its small steps: what is about the work on the request is left out
    chores = r"^[-*]\s*(.*\b(feedback|typing|typo|format\w*|refactor\w*|revert|changelog|news|submodules?|review|lint|rename|pr)\b.*|" + re.escape(subject.strip()) + r")$"
    rest = [x for x in rest if not re.match(chores, x.strip(), re.I) and "submodule" not in x]
    return re.sub(r"\n\s*\n(\s*\n)+", "\n\n", "\n".join([subject, *rest])).strip()


TS_TEST = r"\.(test|spec)\.[cm]?[jt]sx?$|(^|/)(tests?|__tests__)/"
FIX = r"fix|bug|wrong|incorrect|crash|raise|reject|handle|preserve|respect|don't|do not|keep|detect|stop"
NEW_THING = r"\b(feat|add|support|allow|new|implement|introduce|accept)"


def names(src: Path, commit: str, tests: list[str], ask: str) -> str:
    """What the hidden tests call and nobody could know: names that the change brings, that were nowhere before and that the message does not say."""
    def added(paths: list[str]) -> set[str]:
        return {w for x in sh("git", "show", "--format=", commit, "--", *paths, d=src).stdout.splitlines() if x.startswith("+") and not x.startswith("+++") for w in re.findall(r"[A-Za-z_]\w{3,}", x)}
    files = [f for f in sh("git", "show", "--name-only", "--format=", commit, d=src).stdout.split("\n") if re.search(r"\.(py|[cm]?[jt]sx?)$", f) and not re.search(TS_TEST + r"|(^|/)test_", f)]
    both = [w for w in sorted(added(tests) & added(files)) if w not in ask and sh("git", "grep", "-qw", w, f"{commit}~1", d=src).returncode]
    return f"\n\nNames to use: {', '.join(both)}" if both else ""


def candidates_more(src: Path, which: str) -> list[tuple[str, list[str]]]:
    """Fixes and features of a TypeScript project, or the features of a Python project."""
    ts, out = which == "ts", []
    for c in sh("git", "log", "--no-merges", "--format=%h", "-n", "500", d=src).stdout.split():
        rows = [r.split("\t") for r in sh("git", "show", "--numstat", "--format=", c, d=src).stdout.splitlines() if r.count("\t") == 2]
        if not rows or any(a == "-" for a, _, _ in rows):
            continue
        tests = [f for _, _, f in rows if re.search(r"\.(test|spec)\.[cm]?[jt]sx?$" if ts else r"(^|/)tests?/(.*/)?test_[^/]*\.py$|(^|/)test_[^/]*\.py$", f)]
        code = [(int(a) + int(b), f) for a, b, f in rows if re.search(r"\.[cm]?[jt]sx?$" if ts else r"\.py$", f) and not re.search(TS_TEST + r"|(^|/)(docs|bench\w*|examples?|scripts|tasks)/|(^|/)test_", f)]
        subject = sh("git", "log", "-1", "--format=%s", c, d=src).stdout
        if re.match(r"(chore|ci|build|docs|test|style)\b", subject):
            continue
        fix, new = re.search(FIX, subject, re.I), re.search(NEW_THING, subject, re.I)
        if tests and 1 <= len(code) <= (4 if ts else 6) and 8 <= sum(n for n, _ in code) <= (150 if ts else 300) and ((fix or new) if ts else (new and not fix)):
            out.append((c, tests))
    return out


def candidates(src: Path) -> list[tuple[str, list[str]]]:
    out = []
    for c in sh("git", "log", "--no-merges", "--format=%h", "-n", "500", d=src).stdout.split():
        rows = [r.split("\t") for r in sh("git", "show", "--numstat", "--format=", c, d=src).stdout.splitlines() if r.count("\t") == 2]
        if not rows or any(a == "-" for a, _, _ in rows):
            continue
        tests = [f for _, _, f in rows if re.search(r"(^|/)tests?/(.*/)?test_[^/]*\.py$|(^|/)test_[^/]*\.py$", f)]
        code = [(int(a) + int(b), f) for a, b, f in rows if f.endswith(".py") and not re.search(r"(^|/)(tests?|docs|benchmarks|tasks)/|(^|/)test_", f)]
        subject = sh("git", "log", "-1", "--format=%s", c, d=src).stdout
        if tests and 1 <= len(code) <= 4 and 8 <= sum(n for n, _ in code) <= 150 and re.search(r"fix|bug|wrong|incorrect|crash|raise|reject|handle|preserve|respect|don't|do not|keep|detect|stop", subject, re.I):
            out.append((c, tests))
    return out


def tasks(work: Path, which: str) -> None:
    file = work / f"tasks-{which}.json"
    had = [t for t in json.loads(file.read_text()) if t["repo"] in SETS[which]] if file.exists() else []

    lock = threading.Lock()

    def one(repo: str) -> list[dict[str, Any]]:
        if mine := [t for t in had if t["repo"] == repo]:
            return mine
        try:
            src = prepare(work, repo)
        except subprocess.CalledProcessError as exc:
            print(name_of(repo), "left out, it cannot be installed here:", str(exc)[-200:], str(exc.stdout or "")[-300:], flush=True)
            shutil.rmtree(work / "venv" / name_of(repo), ignore_errors=True)
            return []
        found: list[dict[str, Any]] = []
        more = which in ("feature", "ts")
        need = NEW[which] + (0 if which == "feature" else HISTORY)
        for n, (c, t) in enumerate(candidates_more(src, which) if more else candidates(src)):
            d = work / f"check-{which}" / name_of(repo) / "p"
            checkout(work, repo, c, d, t)
            before = results(work, repo, d, t)
            for f in sh("git", "show", "--name-only", "--format=", c, d=src).stdout.split("\n"):
                if f.endswith(".py") or repo in TS and f:
                    got = subprocess.run(["git", "show", f"{c}:{f}"], cwd=src, capture_output=True)
                    if got.returncode == 0:
                        (d / f).parent.mkdir(parents=True, exist_ok=True)
                        (d / f).write_bytes(got.stdout)
            after = results(work, repo, d, t)
            prove = [k for k, ok in after.items() if ok and not before.get(k, False)]
            keep = [k for k, ok in after.items() if ok and before.get(k, False) and str(work) not in k]  # a test with the folder in its name is another one in each run
            if prove and len(prove) <= 60:
                found.append({"repo": repo, "commit": c, "tests": t, "prove": prove, "keep": keep, "ask": words(src, c) + (names(src, c, t, words(src, c)) if more else "")})
                print(name_of(repo), c, len(prove), "prove", len(keep), "keep", found[-1]["ask"][:90].replace("\n", " "), flush=True)
            if len(found) == need:
                break
            if n >= (25 if more else 60) and not found:
                break
        if which in ("last", "final", "feature", "ts") and len(found) < need:
            print(name_of(repo), "left out, it has too few fixes that can be checked here:", len(found), flush=True)
            if which != "feature":
                shutil.rmtree(work / "venv" / name_of(repo), ignore_errors=True)
            return []
        for i, x in enumerate(found):
            x["role"] = "new" if i < NEW[which] else "history"
        with lock:  # a stop in between loses nothing
            had.extend(found)
            file.write_text(json.dumps(had, indent=1))
        return found

    os.nice(5)
    with futures.ThreadPoolExecutor(1 if which == "ts" else 3) as pool:  # the packages of a TypeScript project are large
        got = [x for xs in pool.map(one, SETS[which]) for x in xs]
    file.write_text(json.dumps(got, indent=1))
    shutil.rmtree(work / f"check-{which}", ignore_errors=True)


def claude(work: Path, repo: str, d: Path, ask: str, out: Path, more: list[str], extra: dict[str, str]) -> dict[str, Any]:
    cmd = ["unshare", "-m", "-p", "-f", "--mount-proc", "--kill-child", "sh", "-c", ALONE, "sh", str(d.parent / "env"), str(work), name_of(repo), "claude", "-p", ask, "--model", MODEL, "--output-format", "stream-json", "--verbose", "--permission-mode", "acceptEdits",
           "--allowedTools", "Bash", "Read", "Edit", "Write", "Grep", "Glob", "--max-turns", "80", "--setting-sources", "project", "--strict-mcp-config", *more]
    started = time.time()
    with (out / "events.jsonl").open("w") as f:
        try:
            subprocess.run(cmd, cwd=d, env=env_of(work, repo, d) | extra, stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, timeout=900)
        except subprocess.TimeoutExpired:
            pass
    events = []
    for x in (out / "events.jsonl").open(errors="replace"):
        with contextlib.suppress(ValueError):  # two processes sometimes write into the same line
            events.append(json.loads(x))
    events = [e for e in events if isinstance(e, dict)]
    end = next((e for e in reversed(events) if e.get("type") == "result"), {})
    usage = [u for u in (end.get("modelUsage") or {}).values()]
    kinds = ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens")
    return {"seconds": round(time.time() - started, 1), "turns": end.get("num_turns", 0), "cost": end.get("total_cost_usd", 0), "tokens": sum(u.get(k, 0) for u in usage for k in kinds),
            **{k: sum(u.get(k, 0) for u in usage) for k in kinds}, "end": end.get("subtype", "no end"), "session": end.get("session_id", "")}


def dress(work: Path, arm: str, repo: str, d: Path) -> tuple[list[str], dict[str, str]]:
    """What an arm adds to Claude Code: its settings in the project, kept out of git."""
    with (d / ".git/info/exclude").open("a") as f:
        f.write(".claude\n.mcp.json\nCLAUDE.md\n" if not (d / "CLAUDE.md").exists() else ".claude\n.mcp.json\n")
    if arm == "rtk":  # what `rtk init` writes, for this project only
        home = Path(tempfile.mkdtemp(dir=d.parent))
        subprocess.run(["rtk", "init", "-g", "--auto-patch"], cwd=d, env=os.environ | {"HOME": str(home)}, check=True, capture_output=True, stdin=subprocess.DEVNULL)
        shutil.copytree(home / ".claude", d / ".claude", dirs_exist_ok=True)
        about = (d / ".claude/RTK.md").read_text()
        md = d / "CLAUDE.md"
        md.write_text((md.read_text() + "\n\n" if md.exists() else "") + about)
        return [], {}
    if arm.startswith("nightskill"):
        from nightskill import copilot

        return copilot.bench_dress(work / "data" / arm / name_of(repo), d, MODEL)
    return [], {}


ASK = {"feature": "\n\nThat is what should change in this repository. Please do it. Do not commit.", "question": "",
       "tests": "\n\nThat is what the last commit here did. It came without tests. Please write them, where the project has its tests and in the way it writes them. Change nothing else, and do not commit."}
IS_TEST = r"(^|/)(tests?|testing|t)/|(^|/)test_[^/]*\.py$"


def changed_code(work: Path, task: dict[str, Any]) -> list[str]:
    """The files of a commit that are not tests."""
    said = sh("git", "show", "--name-only", "--format=", task["commit"], d=work / "src" / name_of(task["repo"])).stdout
    return [f for f in said.split("\n") if f and not re.search(IS_TEST, f)]


def apply_change(work: Path, task: dict[str, Any], d: Path) -> None:
    """The commit without its tests, as the last one of the history."""
    for f in changed_code(work, task):
        got = subprocess.run(["git", "show", f"{task['commit']}:{f}"], cwd=work / "src" / name_of(task["repo"]), capture_output=True)
        if got.returncode == 0:
            (d / f).parent.mkdir(parents=True, exist_ok=True)
            (d / f).write_bytes(got.stdout)
        else:
            (d / f).unlink(missing_ok=True)
    subprocess.run(["git", "add", "-A"], cwd=d, check=True)
    subprocess.run(["git", "-c", "user.name=dev", "-c", "user.email=dev@localhost", "commit", "-q", "--no-verify", "-m", task["ask"]], cwd=d, check=True)


def proves_nothing(work: Path, task: dict[str, Any], d: Path) -> list[str]:
    """What is wrong with tests that were written for a change: they have to pass with it, and one of them has to fail without it."""
    said = sh("git", "status", "--porcelain", "-uall", d=d).stdout
    files = [f for x in said.split("\n") if (f := x[3:].strip('"')).endswith(".py") and re.search(IS_TEST, f) and (d / f).is_file() and "conftest" not in f]
    if not files:
        return ["no tests"]
    code = [f for f in changed_code(work, task) if f.endswith(".py")]
    subprocess.run(["git", "checkout", "-q", "HEAD", "--", *code], cwd=d, check=True)
    after = results(work, task["repo"], d, files)
    with tempfile.TemporaryDirectory(dir=d.parent) as away:  # the tests before, to know which were broken already
        old = checkout(work, task["repo"], task["commit"], Path(away) / "old")
        apply_change(work, task, old)
        was = results(work, task["repo"], old, [f for f in files if (old / f).exists()]) if any((old / f).exists() for f in files) else {}
    subprocess.run(["git", "checkout", "-q", "HEAD~1", "--", *code], cwd=d, check=True)
    before = results(work, task["repo"], d, files)
    broken = [k for k, ok in after.items() if not ok and was.get(k, True)]
    return broken or ([] if any(ok and not before.get(k) for k, ok in after.items()) else ["no test fails without the change"])


def missing(said: str, need: list[str]) -> list[str]:
    """The facts that an answer does not name."""
    return [x for x in need if not re.search(x, said, re.I)]


def kinds(work: Path) -> None:
    """Work of three other kinds (copilot_kinds.json): features, tests for a change, and questions about the code."""
    known = {t["commit"]: t for f in ("feature", "last") for t in json.loads((work / f"tasks-{f}.json").read_text())}
    rows = json.loads(Path(__file__).with_name("copilot_kinds.json").read_text())
    (work / "tasks-kinds.json").write_text(json.dumps([{**known[r["commit"]], **r, "role": "new"} for r in rows], indent=1))


def one_run(work: Path, arm: str, task: dict[str, Any], n: int, top: str = "runs") -> dict[str, Any]:
    key = f"{arm}-{name_of(task['repo'])}-{task['commit']}-{n}"
    out = work / top / key
    if (out / "result.json").exists():
        return json.loads((out / "result.json").read_text())
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    d = checkout(work, task["repo"], task["commit"], work / "w" / f"{top}-{key}" / name_of(task["repo"]))
    kind = task.get("kind", "feature")
    if kind == "tests":
        apply_change(work, task, d)
    ask = task["ask"] + ASK[kind]
    more, extra = dress(work, arm, task["repo"], d)
    row = {"arm": arm, "repo": task["repo"], "task": task["commit"], "n": n, **claude(work, task["repo"], d, ask, out, more, extra)}
    if (d.parent / "ahead.jsonl").exists():  # what the small model that goes ahead costs is counted too
        went = [json.loads(x) for x in (d.parent / "ahead.jsonl").open()]
        row |= {"ahead": went, "cost": row["cost"] + sum(x["usd"] for x in went), "tokens": row["tokens"] + sum(x["tokens"] for x in went)}
    broken = [x for x in (out / "events.jsonl").open() if '"hook_response"' in x[:80] and json.loads(x).get("outcome") == "error"]
    if broken:  # then it was not nightskill that was measured
        raise SystemExit(f"{key}: a hook did not run: {broken[0][:600]}")
    if not row["tokens"]:  # the login or the network failed, not the work
        shutil.rmtree(out)
        raise SystemExit(f"{key}: Claude Code did not run")
    (out / "diff").write_text(sh("git", "diff", d=d).stdout)
    if kind == "question":
        said = [e.get("result") or "" for x in (out / "events.jsonl").open(errors="replace") if x.startswith("{") and (e := json.loads(x)).get("type") == "result"]
        bad = missing(said[-1] if said else "", task["need"]) + (["it changed the code"] if (out / "diff").read_text() else [])
    elif kind == "tests":
        bad = proves_nothing(work, task, d)
    else:
        put_tests(work, task["repo"], task["commit"], d)
        got = results(work, task["repo"], d, task["tests"])
        bad = [k for k in task["prove"] + task["keep"] if not got.get(k) and str(work) not in k]
    row |= {"ok": not bad, "bad": len(bad), "first_bad": bad[:3]}
    (out / "result.json").write_text(json.dumps(row))
    shutil.rmtree(d.parent, ignore_errors=True)
    print(arm, name_of(task["repo"]), task["commit"], n, "ok" if row["ok"] else f"NO {len(bad)}", row["turns"], "turns", row["tokens"], f"${row['cost']:.4f}", row["seconds"], flush=True)
    return row


def load(work: Path, which: str, role: str) -> list[dict[str, Any]]:
    return [t for t in json.loads((work / f"tasks-{which}.json").read_text()) if os.environ.get("BENCH_ROLE", role) in (t["role"], "all") and t["commit"] in os.environ.get("BENCH_TASKS", t["commit"])]


def many(work: Path, arm: str, todo: list[dict[str, Any]], times: int, top: str = "runs") -> None:
    with futures.ThreadPoolExecutor(int(os.environ.get("BENCH_JOBS", "3"))) as pool:
        list(pool.map(lambda x: one_run(work, arm, x[1], x[0], top), [(n, t) for n in range(times) for t in todo]))


WHAT = {"dev": "Fixes that nightskill was developed on", "test": "20 bug fixes in five projects, with the parts of nightskill that were there at first", "held": "18 bug fixes in nine projects that nobody had looked at",
        "last": "15 of 24 bug fixes in twelve projects that nobody had looked at, ended early", "final": "16 bug fixes in eight projects that nobody had looked at, three times on each side",
        "feature": "17 new features, one in each of 17 projects, three times on each side", "kinds": "4 new features, tests for 4 changes and 4 questions about code, in 12 projects, once on each side", "ts": "14 bug fixes in seven TypeScript and JavaScript projects that nobody had looked at, three times on each side"}


def spread(rows: list[dict[str, Any]], arm: str, base: str, of: str) -> dict[str, Any]:
    """The change of a sum against another arm, and the range that fits: tasks are drawn again, 4,000 times."""
    by: dict[str, dict[str, list[float]]] = {}
    for r in rows:
        by.setdefault(r["task"], {}).setdefault(r["arm"], []).append(r[of])
    both = [(statistics.mean(v[arm]), statistics.mean(v[base])) for v in by.values() if arm in v and base in v]
    rnd = random.Random(1)
    draws = []
    for _ in range(4000):
        s = [both[rnd.randrange(len(both))] for _ in both]
        draws.append(sum(a for a, _ in s) / sum(b for _, b in s) - 1)
    draws.sort()
    return {"change": round(sum(a for a, _ in both) / sum(b for _, b in both) - 1, 3), "95 percent": [round(draws[100], 3), round(draws[3899], 3)], "tasks cheaper": f"{sum(a < b for a, b in both)} of {len(both)}"}


def same_cache(r: dict[str, Any]) -> float:
    """The cost of a run as if the cache were kept for five minutes on every side: then the cache time that nightskill chose saves nothing."""
    from nightskill.copilot import price

    put_in, said, again = price(MODEL) or (0, 0, 0)
    return (r["inputTokens"] * put_in + r["outputTokens"] * said + r["cacheReadInputTokens"] * again + r["cacheCreationInputTokens"] * put_in * 1.25) / 1e6 + sum(x["usd"] for x in r.get("ahead", []))


def typical(rows: list[dict[str, Any]], arm: str, base: str, of: str) -> float:
    """The change of a task in the middle (geometric mean), which one very long run does not decide."""
    by: dict[str, dict[str, list[float]]] = {}
    for r in rows:
        by.setdefault(r["task"], {}).setdefault(r["arm"], []).append(math.log(r[of]))
    return round(math.exp(statistics.mean(statistics.mean(v[arm]) - statistics.mean(v[base]) for v in by.values() if arm in v and base in v)) - 1, 3)


def count(work: Path, which: str, out: Path | None) -> None:
    mine = {t["commit"] for t in load(work, which, "new")}
    rows = [r for f in sorted((work / os.environ.get("BENCH_TOP", "runs")).glob("*/result.json")) if (r := json.loads(f.read_text()))["task"] in mine]
    for r in rows:
        r["cost, same cache"] = round(same_cache(r), 6)
    arms = sorted({r["arm"] for r in rows}, key=lambda a: (a != "plain", a))
    summary: dict[str, Any] = {}
    for a in arms:
        mine_rows = [r for r in rows if r["arm"] == a]
        summary[a] = {"right": f"{sum(r['ok'] for r in mine_rows)} of {len(mine_rows)}", **{f"mean {k}": round(statistics.mean(r[k] for r in mine_rows), 5 if k.startswith("cost") else 1) for k in ("tokens", "cost", "cost, same cache", "turns", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens")}}
        if a != "plain" and "plain" in arms:
            summary[a] |= {f"{k} against plain": spread(rows, a, "plain", k) | {"typical": typical(rows, a, "plain", k)} for k in ("cost", "cost, same cache", "tokens", "turns")}
    print(json.dumps(summary, indent=1))
    if out:
        for r in rows:
            r["ahead"] = [{k: v for k, v in x.items() if k != "session"} for x in r.get("ahead", [])]
        said = {"what": os.environ.get("BENCH_WHAT", WHAT[which]), "date": time.strftime("%Y-%m-%d"), "log": f"scripts/bench/copilot.py count {which}"}
        out.write_text(json.dumps({**said, "model": MODEL, "summary": summary, "tasks": [{k: t[k] for k in ("repo", "commit", "kind", "ask", "tests", "need", "role") if k in t} for t in json.loads((work / f"tasks-{which}.json").read_text())], "runs": [{k: v for k, v in r.items() if k != "session"} for r in rows]}, indent=1) + "\n")


def main() -> None:
    work, what, *rest = sys.argv[1:]
    w = Path(work).resolve()
    if what == "kinds":
        kinds(w)
    elif what == "tasks":
        tasks(w, rest[0])
    elif what == "history":
        many(w, "plain", load(w, rest[0], "history"), 1, "history")
    elif what == "learn":
        from nightskill import copilot

        for repo in SETS[rest[0]]:
            copilot.bench_learn(w, repo, name_of(repo), rest[1] if len(rest) > 1 else "nightskill")
    elif what == "run":
        many(w, rest[0], load(w, rest[1], "new"), int(rest[2]), os.environ.get("BENCH_TOP", "runs"))
    elif what == "count":
        count(w, rest[0], Path(rest[1]) if len(rest) > 1 else None)


if __name__ == "__main__":
    main()
