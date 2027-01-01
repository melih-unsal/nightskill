"""Jobs that come back in a git project: Claude Code alone, with a CLAUDE.md, and with the jobs that nightskill learned.

    python scripts/bench/project_jobs.py WORK learn                  # Claude does each job twice, nightskill learns from the second
    python scripts/bench/project_jobs.py WORK teach                 # only the second half: nightskill learns from the sessions that are there
    python scripts/bench/project_jobs.py WORK run plain 2            # or claude-md, or nightskill: each job with three new inputs, twice
    python scripts/bench/project_jobs.py WORK often pallets/flask ...  # how many commits of people in public projects are like an earlier one
    python scripts/bench/project_jobs.py WORK count OUT.json

Eight jobs in eight public projects with their real history, all of them new to nightskill's code. They were tried in two rounds. The first one (--first)
showed a mistake: a value that is a line of a list, "- Fixed a crash", was refused. It was fixed, and then the second round (--second) was done. The numbers
of both are given. With --written-with these are the eight jobs the code was written with. A new request starts where the last one ended, as in real life:
with the commit in the project that the job was learned from. A program checks each result, no model: the files, the message, the tag, the tests of the
project. WORK is an empty folder outside of this repository. It needs the claude command, signed in, and about 2 GB of space."""

from __future__ import annotations

import asyncio
import json
import os
import random
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from nightskill import project_job as P
from nightskill import watch

MODEL = "claude-haiku-5-5"
REPOS = {"click": ("https://github.com/pallets/click", "fb0a8e1a6283e5267478120a6cc0a01909fff3b0"),
         "nightskill": ("https://github.com/melih-unsal/nightskill", "5c5d362"),
         "requests": ("https://github.com/psf/requests", "c184a0aa7339f34552864ca8adcd1b9b5191e9ea"),
         "flask": ("https://github.com/pallets/flask", "22d924701a6ae2e4cd01e9a15bbaf3946094af65"),
         "express": ("https://github.com/expressjs/express", "2b40687138943154feb41dbf378b3c795db54c72"),
         "llm": ("https://github.com/simonw/llm", "57caccaf48cd7cac0db6b8c20d38d2d24bb1e077"),
         "pre-commit": ("https://github.com/pre-commit/pre-commit", "60e3452a00754579c1ccc60af5880fd4ec7586f4"),
         "fd": ("https://github.com/sharkdp/fd", "5affead914165b146cfc7d2e0a8a571906e6c892"),
         "datasette": ("https://github.com/simonw/datasette", "fa8ff0888421c6a68da33ac223072d0afbbc7462"),
         "disposable-email-domains": ("https://github.com/disposable-email-domains/disposable-email-domains", "5eb01f8b3f0a3b350f0a6100a70e99347e38e656"),
         "typer": ("https://github.com/fastapi/typer", "a5823002313021dc32e2848a6e69e5703dbd82da"),
         "globals": ("https://github.com/sindresorhus/globals", "20a15827d2c107e8ac08b4b8c0ba2b9887ac8e87"),
         "rich": ("https://github.com/Textualize/rich", "7d1483398facc2a90e7dd247cf5a355980fb2d97"),
         "codespell": ("https://github.com/codespell-project/codespell", "90a54ae87c06e0de4456e76db5cbbfd30a9cd9a4")}
NEEDS = {"nightskill": ["[dev]"], "requests": ["", "pytest-httpbin", "trustme", "PySocks"], "express": [], "fd": [], "globals": [], "codespell": ["", "build", "chardet", "pre-commit", "pytest-cov", "pytest-dependency", "Pygments", "ruff", "mypy", "tomli"], "disposable-email-domains": ["-r", "requirements.txt"],
         "llm": ["", "cogapp", "numpy", "pytest-asyncio", "pytest-recording", "httpx2-pytest>=2", "syrupy", "llm-echo==0.3a3", "sphinx==7.2.6", "furo==2023.9.10",
                 "sphinx-copybutton", "sphinx-markdown-builder==0.6.8", "myst-parser"], "flask": ["", "pytest<9"]}
COMMANDS = {"pytest": "from pytest import main", "pre-commit": "from pre_commit.main import main", "codespell": "from codespell_lib import main", "nightskill": "from nightskill.cli import main", "cog": "from cogapp import main", "sphinx-build": "from sphinx.cmd.build import main", "llm": "from llm.cli import cli as main"}
WRITTEN_WITH = {
    "release": ("click", 'Release version {version}: set it in pyproject.toml, give the section on top of CHANGES.md this version and the line "Released {date}" in '
                         'place of "Unreleased", run the tests in tests/test_basic.py, commit all of it as "Release version {version}" and make the tag {version}. Do not push.',
                [], {"version": "9.0.0", "date": "2027-01-11"},
                [{"version": "9.1.0", "date": "2027-03-02"}, {"version": "9.0.0rc1", "date": "2027-01-04"}, {"version": "10.0.0", "date": "2027-06-30"}]),
    "example": ("click", 'Add an example app called {name} under examples/, set up like the others there. Its command prints "{text}". Try it, then commit it as '
                         '"Add the {name} example".', [{"name": "greeter", "text": "Good morning"}], {"name": "planets", "text": "Eight of them"},
                [{"name": "clock", "text": "It is time for tea"}, {"name": "weather", "text": "Sunny, with wind from the north"}, {"name": "dice", "text": "You rolled a six"}]),
    "bump": ("nightskill", "Set the version of nightskill to {version} and the version of the desktop app in studio/desktop to {app} everywhere it has to change, the "
                           'lock files too. Run tests/test_cli.py and commit it as "{version}, and version {app} of the app".', [], {"version": "0.9.52", "app": "1.0.27"},
             [{"version": "0.9.60", "app": "1.0.31"}, {"version": "0.10.0", "app": "1.1.0"}, {"version": "1.0.0", "app": "2.0.0"}]),
    "text": ("nightskill", 'Add the text {key} to studio/src/text.ts, in English "{en}" and in Turkish "{tr}". Commit it as "Add the text {key}".',
             [{"key": "jobs.empty", "en": "No jobs yet", "tr": "Burada bir kay\u0131t yok"}], {"key": "home.welcome", "en": "Nice to have you here", "tr": "Seni burada g\u00f6rmek g\u00fczel"},
             [{"key": "home.hello", "en": "Good to see you", "tr": "Merhaba, yine bekleriz"}, {"key": "runs.retry", "en": "Try the failed rows again", "tr": "Bir kez daha dene"},
              {"key": "flow.nickname", "en": "Give it another name", "tr": "Yeni bir ad ver"}]),
    "requests-release": ("requests", 'Release Requests {version}, dated {date}: a section for it in HISTORY.md below "dev" with the one line "- {note}", and its version and build '
                                     'number in the code. Run tests/test_structures.py, then commit it as "v{version}". Do not push.',
                         [], {"version": "2.34.3", "date": "2027-01-11", "note": "Fixed a typo in the message of a timeout."},
                         [{"version": "2.35.0", "date": "2027-02-20", "note": "Dropped support for Python 3.10."}, {"version": "2.34.12", "date": "2027-03-01", "note": "Cookies keep their order."},
                          {"version": "3.0.0", "date": "2027-09-09", "note": "Removed what was deprecated in 2.x."}]),
    "flask-start": ("flask", "Start version {version} the way the earlier ones were started, in CHANGES.rst, pyproject.toml and uv.lock. Run tests/test_config.py, then commit it as "
                             '"start version {version}". Do not push.', [], {"version": "3.1.4"}, [{"version": "3.2.0"}, {"version": "3.10.0"}, {"version": "4.0.0"}]),
    "express-release": ("express", 'Release Express {version}: on top of History.md a section "{version} / {date}" with the one line "* {note}", and the version in package.json. '
                                   'Commit it as "{version}". Do not push.', [], {"version": "5.3.1", "date": "2027-01-11", "note": "deps: qs@6.16.1"},
                        [{"version": "5.4.0", "date": "2027-04-02", "note": "Add a limit for the length of a path"}, {"version": "5.3.2", "date": "2027-02-14", "note": "Fix a wrong ETag for an empty body"},
                         {"version": "6.0.0", "date": "2028-01-01", "note": "Drop Node.js 18, 20 and 21"}]),
    "llm-model": ("llm", "Add the OpenAI model {model} to llm, next to the last one of its kind and with the same options. Bring the docs up to date with cog, see the Justfile, but call "
                         'cog and pytest directly, without uv. Run tests/test_cli_openai_models.py, then commit it as "Add {model}". Do not push.',
                  [{"model": "gpt-6.3-sol"}], {"model": "gpt-6.3-terra"}, [{"model": "gpt-6.4-astra"}, {"model": "gpt-7-sol"}, {"model": "gpt-6.4-luna"}]),
}
FIRST = {
    "pre-commit-release": ("pre-commit", 'Release pre-commit {version}, dated {date}: on top of CHANGELOG.md a section for it with the heading "Fixes" and the one line "- {note}", and the '
                                         'version in setup.cfg. Commit it as "v{version}". Do not push.',
                           [], {"version": "4.7.1", "date": "2027-01-11", "note": "Fix a crash when the cache folder is read-only."},
                           [{"version": "4.8.0", "date": "2027-02-20", "note": "Fix the order of hooks with the same id."}, {"version": "4.7.2", "date": "2027-03-01", "note": "Fix a typo in the help text."},
                            {"version": "5.0.0", "date": "2027-09-09", "note": "Fix colors on terminals with a light background."}]),
    "fd-release": ("fd", 'Release fd {version}: in CHANGELOG.md "Upcoming release" becomes the version, and above it comes a new "Upcoming release" with the same four headings and '
                         'nothing in them. Set the version in Cargo.toml and Cargo.lock, without a build. Commit it as "v{version} Release". Do not push.',
                   [], {"version": "10.5.3"}, [{"version": "10.6.0"}, {"version": "10.5.4"}, {"version": "11.0.0"}]),
    "datasette-release": ("datasette", 'Release Datasette {version}, dated {date}: on top of docs/changelog.rst a section like the others, with its label and the one line "- {note}", and the '
                                       'version in datasette/version.py. Commit it as "Release {version}". Do not push.',
                          [], {"version": "1.0a50", "date": "2027-01-11", "note": "Fixed the width of the menu on phones."},
                          [{"version": "1.0a51", "date": "2027-02-20", "note": "Faster startup with many databases."}, {"version": "1.1a0", "date": "2027-03-01", "note": "New theme for the query page."},
                           {"version": "1.0a100", "date": "2027-09-09", "note": "Dropped support for Python 3.10."}]),
    "domain": ("disposable-email-domains", 'Add the domain {domain} to the blocklist, in its place in the alphabet, and check the list with verify.py. Commit it as "Add {domain} to blocklist". '
                                           "Do not push.", [], {"domain": "demo-inbox.com"}, [{"domain": "another-demo-inbox.com"}, {"domain": "my-demo-inbox.net"}, {"domain": "zero-demo-inbox.org"}]),
}
SECOND = {
    "typer-release": ("typer", 'Release Typer {version}, dated {date}: in docs/release-notes.md the latest changes get a heading for this version, as in the releases before, and '
                               'set the version in typer/__init__.py. Commit it as "\U0001f516 Release version {version}". Do not push.',
                      [], {"version": "0.36.0", "date": "2027-01-11"},
                      [{"version": "0.37.0", "date": "2027-02-20"}, {"version": "0.36.1", "date": "2027-03-01"}, {"version": "1.0.0", "date": "2027-09-09"}]),
    "globals-release": ("globals", 'Release version {version}: set it in package.json, commit it as "{version}" and make the tag v{version}. Do not push.',
                        [], {"version": "17.16.0"}, [{"version": "17.17.0"}, {"version": "17.16.1"}, {"version": "18.0.0"}]),
    "rich-release": ("rich", 'Release Rich {version}, dated {date}: in CHANGELOG.md "Unreleased" becomes this version, with its link at the end of the file like the others, and set the '
                             'version in pyproject.toml and uv.lock. Commit it as "bump to {version}". Do not push.',
                     [], {"version": "15.2.0", "date": "2027-01-11"},
                     [{"version": "15.3.0", "date": "2027-02-20"}, {"version": "15.2.1", "date": "2027-03-01"}, {"version": "16.0.0", "date": "2027-09-09"}]),
    "misspelling": ("codespell", 'Add the misspelling {wrong} of {right} to codespell_lib/data/dictionary.txt, in its place in the order of the file. '
                                 'Commit it as "Add {wrong}->{right} to the dictionary". Do not push.',
                    [], {"wrong": "kitchne", "right": "kitchen"}, [{"wrong": "umbrlela", "right": "umbrella"}, {"wrong": "balcnoy", "right": "balcony"}, {"wrong": "teapto", "right": "teapot"}]),
}
JOBS = FIRST | SECOND


def sh(command: str, cwd: Path, env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(command, shell=True, cwd=cwd, env=env, capture_output=True, text=True, timeout=400)


def env_of(d: Path) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k.startswith("GIT_CONFIG_") or not re.search(r"KEY|TOKEN|SECRET|^PYTHON|^NIGHTSKILL", k)}
    return env | {"PATH": f"{d}/.venv/bin:{env['PATH']}", "PYTHONDONTWRITEBYTECODE": "1"}


def project(work: Path, repo: str, d: Path, at: str = "") -> Path:
    """A clone of the project at the commit, with its packages, where its tests work at once."""
    source, (url, commit) = work / "source" / repo, REPOS[repo]
    if not source.exists():
        source.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(["git", "clone", "-q", url, str(source)], check=True)
        subprocess.run([sys.executable, "-m", "venv", str(source / ".venv")], check=True)
        needs = [f"{source}{n}" if n[:1] in ("", "[") else str(source / n) if n.endswith(".txt") else n for n in NEEDS.get(repo, [""])]
        subprocess.run([str(source / ".venv/bin/python"), "-m", "pip", "install", "-q", *([] if repo == "flask" else ["pytest"]), *needs], check=True)
    shutil.rmtree(d, ignore_errors=True)
    subprocess.run(["git", "clone", "-q", "--no-checkout", str(source), str(d)], check=True)
    sh("git sparse-checkout set --no-cone '/*' '!/docs/videos' '!/docs/screenshots' '!/docs/guides'", d)
    sh("git remote remove origin; git config user.name dev; git config user.email dev@example.com", d)
    subprocess.run(["git", "checkout", "-q", "-B", "main", at or commit], cwd=d, check=True)
    (d / ".git/info/exclude").write_text("/.venv\n.pytest_cache\n__pycache__\n*.egg-info\n")
    # its own environment, as after `pip install -e .`: the code in this folder first, then the packages of the source
    subprocess.run([sys.executable, "-P", "-m", "venv", "--without-pip", str(d / ".venv")], check=True)
    mine, packages = (next((v / "lib").glob("python*/site-packages")) for v in (d / ".venv", source / ".venv"))
    (mine / "project.pth").write_text(f"{d / 'src' if (d / 'src').is_dir() else d}\n{packages}\n")
    for name, code in COMMANDS.items():
        if name in ("pytest", repo) or name == "pre-commit" and repo == "codespell" or name in ("cog", "sphinx-build") and repo == "llm":
            (d / ".venv/bin" / name).write_text(f"#!{d}/.venv/bin/python\nimport sys\n{code}\nsys.exit(main())\n")
            (d / ".venv/bin" / name).chmod(0o755)
    return d


def claude(d: Path, ask: str, out: Path, *more: str) -> dict:
    """One request to Claude Code in the project. The sessions, with every step, stay in `out`."""
    began = time.time()
    with out.open("w") as f:
        subprocess.run(["claude", "-p", ask, "--model", MODEL, "--output-format", "stream-json", "--verbose", "--setting-sources", "project", "--strict-mcp-config",
                        "--tools", "Bash,Read,Edit,Write,Grep,Glob", "--allowedTools", "Bash", "Read", "Edit", "Write", "Grep", "Glob", "mcp__nightskill-watch",
                        "--max-turns", "80", *more], cwd=d, env=env_of(d), stdin=subprocess.DEVNULL, stdout=f, stderr=subprocess.STDOUT, timeout=600)
    rows = [json.loads(x) for x in out.read_text().splitlines() if x.startswith("{")]
    end = next((r for r in rows if r.get("type") == "result"), {})
    used = [v.get(k, 0) for v in (end.get("modelUsage") or {}).values() for k in ("inputTokens", "outputTokens", "cacheReadInputTokens", "cacheCreationInputTokens")]
    called = any(b.get("type") == "tool_use" and "nightskill-watch" in b["name"] for r in rows if r.get("type") == "assistant" for b in r["message"]["content"])
    return {"seconds": round(time.time() - began, 1), "turns": end.get("num_turns"), "tokens": sum(used), "cost": end.get("total_cost_usd"), "called": called}


def check(job: str, d: Path, i: dict[str, str]) -> list[str]:
    """What is wrong with the result, or nothing."""
    bad, base = [], sh("git rev-parse start", d).stdout.strip()
    said, names = sh("git log --format=%s start..HEAD", d).stdout.splitlines(), sh("git diff --name-only start HEAD", d).stdout.split()
    want = {"release": "Release version {version}", "example": "Add the {name} example", "bump": "{version}, and version {app} of the app", "text": "Add the text {key}",
            "requests-release": "v{version}", "flask-start": "start version {version}", "express-release": "{version}", "llm-model": "Add {model}",
            "pre-commit-release": "v{version}", "fd-release": "v{version} Release", "datasette-release": "Release {version}", "domain": "Add {domain} to blocklist",
            "typer-release": "\U0001f516 Release version {version}", "globals-release": "{version}", "rich-release": "bump to {version}",
            "misspelling": "Add {wrong}->{right} to the dictionary"}[job]
    if said != [want.format(**i)]:
        bad.append(f"commits: {said}")
    if left := sh("git status --porcelain", d).stdout.strip():
        bad.append(f"not committed: {left[:200]}")

    def has(name: str, text: str) -> None:
        if text not in ((d / name).read_text() if (d / name).is_file() else ""):
            bad.append(f"{name} has no {text!r}")

    if job == "release":
        has("pyproject.toml", f'version = "{i["version"]}"')
        has("CHANGES.md", f"## Version {i['version']}\n\nReleased {i['date']}\n")
        if sh("git tag --points-at HEAD", d).stdout.split() != [i["version"]]:
            bad.append("the tag")
        if set(names) - {"pyproject.toml", "CHANGES.md", "uv.lock"}:
            bad.append(f"also changed {names}")
    if job == "example":
        n = i["name"]
        has(f"examples/{n}/pyproject.toml", f'name = "click-example-{n}"')
        has(f"examples/{n}/pyproject.toml", f'{n} = "{n}:cli"')
        has(f"examples/{n}/README", n)
        ran = sh(f".venv/bin/python -c \"import sys; sys.path[:0] = ['src', 'examples/{n}']; import {n}; {n}.cli([])\"", d)
        if i["text"] not in ran.stdout:
            bad.append("it does not print the text")
        if other := [x for x in names if not x.startswith(f"examples/{n}/") and x not in ("examples/README", "docs/quickstart.md")]:
            bad.append(f"also changed {other}")
    if job == "bump":
        for folder, version in (("frontend", i["version"]), ("studio/desktop", i["app"])):
            lock = json.loads((d / folder / "package-lock.json").read_text())
            if {json.loads((d / folder / "package.json").read_text())["version"], lock["version"], lock["packages"][""]["version"]} != {version}:
                bad.append(f"the versions in {folder}")
        ran = sh(".venv/bin/python -m pytest -q -p no:cacheprovider tests/test_cli.py tests/test_hub.py tests/test_updates.py", d, env_of(d) | {"PYTHONPATH": str(d)})
        if ran.returncode:
            bad.append("tests: " + " ".join(re.findall(r"FAILED \S+", ran.stdout))[:300])
        has("pyproject.toml", f'version = "{i["version"]}"')
    if job == "text":
        has("studio/src/text.ts", f"'{i['key']}': ['{i['en']}', '{i['tr']}']")
        if names != ["studio/src/text.ts"]:
            bad.append(f"changed {names}")

    def only(*files: str) -> None:
        if set(names) != set(files):
            bad.append(f"changed {names}")

    def old(name: str) -> str:
        return sh(f"git show start:{name}", d).stdout

    if job == "requests-release":
        only("HISTORY.md", "src/requests/__version__.py")
        has("src/requests/__version__.py", f'__version__ = "{i["version"]}"\n__build__ = 0x{"".join(f"{int(n):02}" for n in i["version"].split("."))}\n')
        title = f"{i['version']} ({i['date']})"
        if not re.search(rf"\ndev\n---\n.*\n\n{re.escape(title)}\n-{{{len(title)},}}\n\n?- {re.escape(i['note'])}\n\n+2\.34\.3 \(", (d / "HISTORY.md").read_text(), re.S):
            bad.append("the section in HISTORY.md")
        if sh(".venv/bin/python -m pytest -q -p no:cacheprovider tests/test_structures.py", d, env_of(d)).returncode:
            bad.append("tests")
    if job == "flask-start":
        only("CHANGES.rst", "pyproject.toml", "uv.lock")
        title = f"Version {i['version']}"
        if not re.match(rf"{re.escape(title)}\n-{{{len(title)},}}\n\nUnreleased\n\n+Version 3\.1\.4\n", (d / "CHANGES.rst").read_text()):
            bad.append("the section in CHANGES.rst")
        has("pyproject.toml", f'version = "{i["version"]}.dev"')
        has("uv.lock", f'name = "flask"\nversion = "{i["version"]}.dev0"\n')
    if job == "express-release":
        only("History.md", "package.json")
        if not re.fullmatch(rf"{re.escape(i['version'])} / {i['date']}\n=+\n\n?\* {re.escape(i['note'])}\n\n+" + re.escape(old("History.md")), (d / "History.md").read_text()):
            bad.append("the section in History.md")
        if (d / "package.json").read_text() != old("package.json").replace('"version": "5.3.1"', f'"version": "{i["version"]}"'):
            bad.append("package.json")
    if job == "llm-model":
        has("llm/default_plugins/openai_models.py", f'        "{i["model"]}",\n')
        has("docs/openai-models.md", f"\nOpenAI Responses: {i['model']}\n")
        has("docs/usage.md", f"\nOpenAI Responses: {i['model']}\n  Options:\n")
        cog = "cog --check -p \"import sys, os; sys._called_from_test=True; os.environ['LLM_USER_PATH'] = '/tmp'\" README.md docs/*.md"
        if (ran := sh(cog, d, env_of(d))).returncode:
            bad.append(f"cog: {ran.stdout[-200:]}")
        if sh(".venv/bin/python -m pytest -q -p no:cacheprovider tests/test_cli_openai_models.py", d, env_of(d)).returncode:
            bad.append("tests")
        if other := set(names) - {"llm/default_plugins/openai_models.py", "docs/openai-models.md", "docs/usage.md", "docs/changelog.md", "README.md"}:
            bad.append(f"also changed {other}")
    if job == "pre-commit-release":
        only("CHANGELOG.md", "setup.cfg")
        if not re.fullmatch(rf"{re.escape(i['version'])} - {i['date']}\n=+\n\n### Fixes\n\n?- {re.escape(i['note'])}\n\n+" + re.escape(old("CHANGELOG.md")), (d / "CHANGELOG.md").read_text()):
            bad.append("the section in CHANGELOG.md")
        if (d / "setup.cfg").read_text() != old("setup.cfg").replace("\nversion = 4.7.1\n", f"\nversion = {i['version']}\n"):
            bad.append("setup.cfg")
    if job == "fd-release":
        only("CHANGELOG.md", "Cargo.toml", "Cargo.lock")
        rest = old("CHANGELOG.md").partition("# Upcoming release\n")[2]
        if not re.fullmatch(r"# Upcoming release\n+## Features\n+## Bugfixes\n+## Changes\n+## Other\n+" + re.escape(f"# {i['version']}\n{rest}"), (d / "CHANGELOG.md").read_text()):
            bad.append("CHANGELOG.md")
        for name, was in (("Cargo.toml", '\nversion = "{}"\nedition'), ("Cargo.lock", '\nname = "fd-find"\nversion = "{}"\n')):
            if (d / name).read_text() != old(name).replace(was.format("10.5.3"), was.format(i["version"])):
                bad.append(name)
    if job == "datasette-release":
        only("docs/changelog.rst", "datasette/version.py")
        has("datasette/version.py", f'__version__ = "{i["version"]}"\n')
        label, title = re.sub(r"(?<=\d)(?=a)|\.", "_", i["version"]), f"{i['version']} ({i['date']})"
        head, mark, rest = old("docs/changelog.rst").partition(".. _v1_0_a50:\n")
        if not re.fullmatch(re.escape(head) + rf"\.\. _v{label}:\n\n{re.escape(title)}\n-{{{len(title)},}}\n\n- {re.escape(i['note'])}\n\n+" + re.escape(mark + rest), (d / "docs/changelog.rst").read_text()):
            bad.append("the section in docs/changelog.rst")
    if job == "domain":
        only("disposable_email_blocklist.conf")
        if (d / "disposable_email_blocklist.conf").read_text().split() != sorted([*old("disposable_email_blocklist.conf").split(), i["domain"]]):
            bad.append("the list")
    if job == "typer-release":
        only("docs/release-notes.md", "typer/__init__.py")
        head, mark, rest = old("docs/release-notes.md").partition("## Latest Changes\n")
        if not re.fullmatch(re.escape(head + mark) + rf"\n+## {re.escape(i['version'])} \({i['date']}\)\n\n+" + re.escape(rest.lstrip("\n")), (d / "docs/release-notes.md").read_text()):
            bad.append("docs/release-notes.md")
        if (d / "typer/__init__.py").read_text() != old("typer/__init__.py").replace('"0.36.0"', f'"{i["version"]}"'):
            bad.append("typer/__init__.py")
    if job == "globals-release":
        only("package.json")
        if (d / "package.json").read_text() != old("package.json").replace('"version": "17.16.0"', f'"version": "{i["version"]}"'):
            bad.append("package.json")
        if sh("git tag --points-at HEAD", d).stdout.split() != [f"v{i['version']}"]:
            bad.append("the tag")
    if job == "rich-release":
        only("CHANGELOG.md", "pyproject.toml", "uv.lock")
        link = "https://github.com/textualize/rich/compare/v"
        want = old("CHANGELOG.md").replace("## Unreleased\n", f"## [{i['version']}] - {i['date']}\n", 1).replace(
            f"[15.2.0]: {link}", f"[{i['version']}]: {link}15.2.0...v{i['version']}\n[15.2.0]: {link}")
        if (d / "CHANGELOG.md").read_text().lower().split() != want.lower().split():
            bad.append("CHANGELOG.md")
        for name, was in (("pyproject.toml", 'name = "rich"\nversion = "{}"\n'), ("uv.lock", 'name = "rich"\nversion = "{}"\n')):
            if (d / name).read_text() != old(name).replace(was.format("15.2.0"), was.format(i["version"])):
                bad.append(name)
    if job == "misspelling":
        only("codespell_lib/data/dictionary.txt")
        lines = old("codespell_lib/data/dictionary.txt").splitlines()
        if (d / "codespell_lib/data/dictionary.txt").read_text().splitlines() != sorted([*lines, f"{i['wrong']}->{i['right']}"], key=str.lower):
            bad.append("the dictionary")
    return bad if base else ["no start"]


def between(job: str, d: Path) -> None:
    """What the people of the project do between two of these jobs."""
    def sub(name: str, a: str, b: str) -> None:
        text = (d / name).read_text()
        assert a in text, (name, a)
        (d / name).write_text(text.replace(a, b, 1))

    if job == "release":
        (d / "CHANGES.md").write_text("## Version 9.0.1\n\nUnreleased\n\n-   Fix a typo in the help of the parser.\n\n" + (d / "CHANGES.md").read_text())
        sh("git commit -qam 'Start the next version'", d)
    if job == "flask-start":
        sub("pyproject.toml", "3.1.4.dev", "3.1.4")
        sub("uv.lock", "3.1.4.dev0", "3.1.4")
        sub("CHANGES.rst", "Unreleased", "Released 2027-01-20")
        sh("git commit -qam 'release version 3.1.4'", d)
    if job == "typer-release":
        sub("docs/release-notes.md", "## Latest Changes\n", "## Latest Changes\n\n### Fixes\n\n* Fix a typo in the help text.\n")
        sh("git commit -qam 'Update release notes'", d)
    if job == "rich-release":
        sub("CHANGELOG.md", "## [15.2.0]", "## Unreleased\n\n### Fixed\n\n- Fixed a typo in the help text\n\n## [15.2.0]")
        sh("git commit -qam 'Fix a typo'", d)


def learn(work: Path) -> None:
    def one(job: str) -> dict:
        repo, ask, before, now, _ = JOBS[job]
        d, usd = project(work, repo, work / "learn" / job / repo), 0.0
        for n, i in enumerate([*before, now]):
            usd += claude(d, ask.format(**i), work / "learn" / job / f"{n}.jsonl")["cost"] or 0
        return {"job": job, "claude_usd": round(usd, 5)}

    with ThreadPoolExecutor(4) as pool:
        made = list(pool.map(one, JOBS))
    (work / "learned.json").write_text(json.dumps(made))
    teach(work)


def teach(work: Path) -> None:
    """What `nightskill watch` does by itself, here only for the sessions of this measurement."""
    made = json.loads((work / "learned.json").read_text())
    mine = re.sub(r"[^A-Za-z0-9]", "-", str(work / "learn"))
    watch.files = lambda since: sorted((watch.claude_dir() / "projects").glob(f"{mine}-*/*.jsonl"), key=lambda f: f.stat().st_mtime)
    began = time.time()
    jobs = asyncio.run(watch.look(0, 1.0, lambda line: print(" ", line, flush=True)))
    for m in made:
        job = next((j for j in jobs if Path(j.root).parent.name == m["job"]), None)
        note = next((n for f in watch._notes().glob("*.json") if (n := json.loads(f.read_text())).get("job") and job and n["job"] == job.name), {})
        m |= {"learned": job.as_dict() if job else None, "learn_usd": note.get("usd"), "learn_seconds": note.get("seconds")}
        print(m["job"], "->", job.name if job else "nothing", note.get("usd"), note.get("seconds"), flush=True)
    print(f"{time.time() - began:.0f} s")
    (work / "learned.json").write_text(json.dumps(made, indent=1))


def run(work: Path, arm: str, times: int) -> None:
    learned = {m["job"]: m for m in json.loads((work / "learned.json").read_text())}

    def one(a: tuple[str, int, int]) -> None:
        job, k, n = a
        repo, ask, _, _, inputs = JOBS[job]
        out = work / "runs" / f"{arm}-{job}-{k}-{n}"
        if (out / "result.json").exists():
            return
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        d, more = project(work, repo, work / "run" / f"{arm}-{job}-{k}-{n}" / repo), []
        subprocess.run(["git", "fetch", "-q", "--no-tags", str(work / "learn" / job / repo), "main"], cwd=d, check=True)
        subprocess.run(["git", "checkout", "-q", "-B", "main", "FETCH_HEAD"], cwd=d, check=True)
        between(job, d)
        if arm == "claude-md":
            shutil.copy(work / "source" / f"{repo}.CLAUDE.md", d / "CLAUDE.md")
            sh("git add -A && git commit -qm 'Add CLAUDE.md'", d)
        sh("git branch start", d)
        if arm == "nightskill":
            data = out / "data"
            (data / "jobs" / ".watched").mkdir(parents=True)
            (data / "jobs" / ".watched" / "nothing-more.json").write_text('{"usd": 9}')  # the budget of the day is used up, so it learns nothing during the runs
            for other in learned.values():  # all jobs of this project are offered, not only the one that is asked for
                if other.get("learned") and JOBS[other["job"]][0] == repo:
                    os.environ["NIGHTSKILL_DATA_DIR"] = str(data)
                    made = {k: v for k, v in other["learned"].items() if k != "kind"} | {"root": str(d)}
                    (data / "jobs" / f"{made['name']}.yaml").write_text(json.dumps({"kind": "project", **made}, ensure_ascii=False), encoding="utf-8")
            (out / "mcp.json").write_text(json.dumps({"mcpServers": {"nightskill-watch": {"command": sys.executable, "args": ["-P", "-m", "nightskill", "watch", "--serve"], "env": {
                "NIGHTSKILL_DATA_DIR": str(data), **({"PYTHONPATH": p} if (p := os.environ.get("PYTHONPATH")) else {})}}}}))
            more = ["--mcp-config", str(out / "mcp.json")]
        got = claude(d, ask.format(**inputs[k]), out / "events.jsonl", *more)
        bad = check(job, d, inputs[k])
        result = {"arm": arm, "job": job, "inputs": inputs[k], "ok": not bad, **({"bad": bad} if bad else {}), **got}
        (out / "result.json").write_text(json.dumps(result))
        shutil.rmtree(work / "run" / f"{arm}-{job}-{k}-{n}", ignore_errors=True)
        print(arm, job, k, n, "ok" if not bad else f"NO {bad}", got, flush=True)

    with ThreadPoolExecutor(4) as pool:
        list(pool.map(one, [(job, k, n) for n in range(times) for k in range(3) for job in JOBS]))


def claude_md(work: Path) -> None:
    """The CLAUDE.md that Claude Code's own /init writes."""
    for repo in dict.fromkeys(j[0] for j in JOBS.values()):
        d = project(work, repo, work / "run" / "init" / repo)
        got = claude(d, "/init", work / "source" / f"{repo}.init.jsonl")
        shutil.copy(d / "CLAUDE.md", work / "source" / f"{repo}.CLAUDE.md")
        print(repo, got, flush=True)
    shutil.rmtree(work / "run" / "init", ignore_errors=True)


def often(work: Path, names: list[str]) -> None:
    """Of the last 1000 commits of people, how many are like an earlier one, by the rule that `watch` has before it asks a model."""
    def one(name: str) -> dict:
        d = work / "often" / name.replace("/", "--")
        if not d.exists():
            subprocess.run(["git", "clone", "-q", "--no-checkout", "--filter=blob:none", "--single-branch", "--depth", "1300", f"https://github.com/{name}", str(d)], check=True)
        people = [c for c in P.history(d, 1300) if "[bot]" not in c.by and not re.search("renovate|dependabot|crowdin", c.by, re.I) and len(c.parents) == 1][:1000]
        again = [c for n, c in enumerate(people) if any(P.alike(c, e) for e in people[n + 1:])]
        shutil.rmtree(d)
        return {"project": name, "commits": len(people), "like_an_earlier_one": len(again), "examples": [c.subject[:70] for c in again[:3]]}

    with ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(one, names))
    print(*rows, sep="\n")
    (work / "often.json").write_text(json.dumps(rows))


def summary(runs: list[dict], jobs: list[str]) -> dict:
    by = {arm: {job: [r for r in runs if r["arm"] == arm and r["job"] == job] for job in jobs} for arm in ("plain", "claude-md", "nightskill")}

    def mean(rows: list[dict], what: str) -> float:
        return sum(r[what] for r in rows) / len(rows)

    said: dict = {"runs_per_side": {a: sum(map(len, v.values())) for a, v in by.items()}, "right": {a: sum(r["ok"] for v in by[a].values() for r in v) for a in by},
                  "job_was_called": sum(r["called"] for v in by["nightskill"].values() for r in v),
                  "mean": {a: {w: round(sum(mean(v, w) for v in by[a].values()) / len(jobs), 5) for w in ("tokens", "cost", "turns")} for a in by},
                  "mean_by_job": {a: {j: {w: round(mean(v, w), 5) for w in ("tokens", "cost", "turns")} for j, v in by[a].items()} for a in by}}
    random.seed(1)
    said["nightskill_against"] = {}
    for other in ("plain", "claude-md"):
        for what in ("tokens", "cost"):
            def less(names: list[str], pick) -> float:  # noqa: ANN001
                return sum(mean(pick(by["nightskill"][j]), what) for j in names) / sum(mean(pick(by[other][j]), what) for j in names) - 1
            again = sorted(less(random.choices(jobs, k=len(jobs)), lambda v: random.choices(v, k=len(v))) for _ in range(4000))
            said["nightskill_against"][f"{other}: {what}"] = {"change": round(less(jobs, lambda v: v), 3), "95 percent": [round(again[100], 3), round(again[3899], 3)]}
    return said


def count(work: Path, out: Path) -> None:
    runs = [json.loads(f.read_text()) for f in sorted((work / "runs").glob("*/result.json"))]
    said = {name: summary(runs, list(jobs)) for name, jobs in (("all", JOBS), ("first_round", FIRST), ("second_round", SECOND))}
    learned = json.loads((work / "learned.json").read_text())
    for m in learned:
        m["learned"] = {k: v for k, v in (m["learned"] or {}).items() if k != "root"}
    about = {"what": "Eight jobs that come back, in eight public projects with their real history, done by Claude Code alone, with the CLAUDE.md that /init writes, and with the jobs that "
                     "nightskill learned. Each job with three new inputs, twice per side. A program checked each result. After the first round nightskill was changed: it had refused "
                     "values that start with a dash and a space.", "date": time.strftime("%Y-%m-%d"), "model": MODEL,
             "log": "tokens, cost and turns are from the last line of each Claude Code session (all tokens it reports, also those from its cache); learn_usd is what nightskill watch noted",
             "script": "scripts/bench/project_jobs.py", "asked": {j: v[1] for j, v in JOBS.items()}}
    if (f := work / "not-counted.json").exists():
        about["not_counted"] = json.loads(f.read_text())
    often_it = {"how_often": json.loads(f.read_text())} if (f := work / "often.json").exists() else {}
    out.write_text(json.dumps({**about, "summary": said, **often_it, "learned": learned, "runs": runs}, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(said, indent=1))


if __name__ == "__main__":
    folder, what, *rest = Path(sys.argv[1]).resolve(), *(a for a in sys.argv[2:] if not a.startswith("--"))
    JOBS = WRITTEN_WITH if "--written-with" in sys.argv else FIRST if "--first" in sys.argv else SECOND if "--second" in sys.argv else JOBS
    if what == "learn":
        learn(folder)
        claude_md(folder)
    elif what == "teach":
        teach(folder)
    elif what == "run":
        run(folder, rest[0], int(rest[1]))
    elif what == "often":
        often(folder, rest)
    else:
        count(folder, Path(rest[0]))
