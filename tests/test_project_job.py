"""A job that comes back in a git project becomes a script, and only one that proves itself on copies of the project."""

from __future__ import annotations

import json
import os
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from nightskill import jobs, watch
from nightskill import project_job as P

GOOD = '''import json
import re
import subprocess
import sys


def main():
    i = json.loads(sys.argv[1])
    text = open("version.txt").read()
    new, n = re.subn(r"^version .*$", "version " + i["version"], text, flags=re.M)
    if n != 1:
        sys.exit("no version in version.txt")
    open("version.txt", "w").write(new)
    subprocess.run(["git", "commit", "-qam", "Release " + i["version"]], check=True)
    subprocess.run(["git", "tag", i["version"]], check=True)
    print("Released " + i["version"] + ". Left to do: push it")


main()
'''


def sh(d: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=d, check=True, capture_output=True, text=True).stdout


def release(d: Path, version: str, more: str = "") -> None:
    (d / "version.txt").write_text(f"name demo\nversion {version}\nowner me\n{more}")
    sh(d, "add", "-A")
    sh(d, "commit", "-qm", f"Release {version}\n\nCo-Authored-By: An Agent <agent@example.com>")
    sh(d, "tag", version)


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.setattr(jobs, "folder", lambda: tmp_path / "data")
    monkeypatch.setattr(jobs, "folders", lambda: [tmp_path / "data"])
    d = tmp_path / "demo"
    d.mkdir()
    sh(d, "init", "-q", "-b", "main")
    sh(d, "config", "user.name", "dev")
    sh(d, "config", "user.email", "dev@example.com")
    (d / "other.txt").write_text("something\n")
    sh(d, "add", "-A")
    subprocess.run(["git", "commit", "-qm", "Start", "--date", "2020-01-01T00:00:00"], cwd=d, check=True, env={**os.environ, "GIT_COMMITTER_DATE": "2020-01-01T00:00:00"})
    return d


def asked(d: Path, version: str = "1.3.0", reply: str = "", commands: tuple[str, ...] = ()) -> P.Work:
    w = P.Work("s", f"Release version {version}", str(d), began=time.time() - 3, ended=time.time() + 1, done=True, answer="Done.", reply=reply)
    w.steps = [("Bash", {"command": c}, "ok") for c in (*commands, f"sed -i s/1/2/ version.txt && git commit -am 'Release {version}' && git tag {version}")]
    return w


def old_release(d: Path, version: str) -> None:
    release(d, version)
    subprocess.run(["git", "commit", "-q", "--amend", "--no-edit"], cwd=d, check=True,
                   env={**os.environ, "GIT_COMMITTER_DATE": "2021-01-01T00:00:00"})


def written(script: str = GOOD, value: str = "1.3.0", other: str = "2.0.0", **more: object) -> P.Written:
    return P.Written(again=True, name="Release version", description="Releases it.", script=script,
                     inputs=[P.Input(name="version", description="the version", value=value, other=other)], **more)


def reader(*answers: P.Written | None):
    left = list(answers)

    async def ask(system, text, form):
        ask.texts.append(text)
        return left.pop(0)

    ask.texts = []
    return ask


def test_the_first_of_its_kind_costs_nothing(project):
    release(project, "1.3.0")
    with pytest.raises(P.ProjectJobError, match="first of its kind"):
        P.change(asked(project))


@pytest.mark.parametrize(("a", "b", "same"), [
    (("Release version 9.0.0", ["CHANGES.md", "pyproject.toml"]), ("Release 8.5.1 (#3908)", ["CHANGES.md", "pyproject.toml"]), True),
    (("Add the clock example", ["examples/clock/README", "examples/clock/clock.py"]), ("Add the dice example", ["examples/dice/README", "examples/dice/dice.py"]), True),
    (("0.9.52, and version 1.0.27 of the app", ["a.toml", "web/package.json"]), ("0.9.51, and version 1.0.26 of the app", ["a.toml", "web/package.json"]), True),
    (("v2.1", ["a.toml"]), ("v2.0", ["a.toml"]), True),
    (("v2.1", ["a.toml"]), ("v2.0", ["README.md"]), False),
    (("Add the text home.welcome", ["src/text.ts"]), ("Add the text jobs.empty", ["src/text.ts"]), True),
    (("Fix the crash on start", ["src/app.py"]), ("Fix the crash on exit", ["src/app.py"]), False),
    (("Fix the crash on start", ["src/app.py"]), ("Fix a typo", ["README.md"]), False),
    (("Release 2.0", ["pyproject.toml"]), ("Release the lock in close()", ["src/lock.py"]), False),
])
def test_commits_of_the_same_kind(a, b, same):
    assert P.alike(*(P.Commit("x", [], 0, "me", *c) for c in (a, b))) is same


async def test_a_job_that_came_back_is_learned_and_runs_without_a_model(project):
    old_release(project, "1.2.0")
    release(project, "1.3.0")
    ask = reader(written())
    job = await P.learn(asked(project), ask, lambda _: None)
    P.save(job)
    assert (job.name, job.files, P.load("release-version")) == ("release-version", ["version.txt"], job)
    assert 'An earlier commit like it: Release 1.2.0' in ask.texts[0]
    assert P.of_project(project) == {"release-version": job} and P.of_project(project.parent) == {}
    assert sh(project, "log", "--format=%s", "-1").strip() == "Release 1.3.0"  # it was tried on copies only
    assert P.run(job, {"version": "1.4.0"}, project) == "Released 1.4.0. Left to do: push it"
    assert sh(project, "log", "--format=%s", "-1").strip() == "Release 1.4.0" and "1.4.0" in sh(project, "tag")
    assert jobs.load("release-version") is None


@pytest.mark.parametrize(("change", "why"), [
    (lambda s: s.replace('"version " + i["version"]', '"version 1.3.0"'), "written in it"),
    (lambda s: s.replace('"Release " + i', '"Releases " + i'), "commit message"),
    (lambda s: s.replace('    subprocess.run(["git", "tag", i["version"]], check=True)\n', ""), "tags"),
    (lambda s: s.replace('"w").write(new)', '"w").write(new + "more")'), "version.txt, line 4"),
    (lambda s: s.replace('    subprocess.run(["git", "commit"', '    open("new.txt", "w").write("x")\n    subprocess.run(["git", "commit"'), "not all of it was committed"),
    (lambda s: s.replace('i["version"], text', '(i["version"] if i["version"] < "2" else "x"), text'), "with other inputs"),
    (lambda s: s + "\nsubprocess.run(['git', 'push'])\n", "git push: that is left to the agent"),
])
async def test_a_script_that_does_something_else_is_not_kept(project, change, why):
    old_release(project, "1.2.0")
    release(project, "1.3.0")
    ask = reader(written(change(GOOD)), written())
    await P.learn(asked(project), ask, lambda _: None)
    assert why in ask.texts[1]


async def test_what_needs_thought_or_never_works_is_no_job(project):
    old_release(project, "1.2.0")
    release(project, "1.3.0")
    with pytest.raises(P.ProjectJobError, match="needs thought"):
        await P.learn(asked(project), reader(P.Written(again=False)), lambda _: None)
    with pytest.raises(P.ProjectJobError, match="no script of it did the same"):
        await P.learn(asked(project), reader(None, None, None, written("main(")), lambda _: None)


def test_an_input_is_only_what_was_asked_for(project):
    old_release(project, "1.2.0")
    release(project, "1.3.0")
    w, ch = asked(project), P.change(asked(project))
    assert "not in the request" in P.wrong(written(value="a fine day"), w, ch)
    assert "has to differ" in P.wrong(written(other="1.3.0"), w, ch)


NOTED = GOOD.replace('    open("version.txt"', '    new += i["note"]\n    open("version.txt"', 1)


def test_a_text_that_only_fits_this_one_is_an_input_that_the_agent_words_anew(project):
    old_release(project, "1.2.0")
    release(project, "1.3.0", "The one with\nthe planets.\n")
    w, ch = asked(project), P.change(asked(project))

    def note(value: str, other: str = "The one with the clock.\n", worded: bool = True) -> P.Written:
        out = written(NOTED)
        out.inputs.append(P.Input(name="note", description="what is in it", value=value, other=other, worded=worded))
        return out

    assert P.wrong(note("The one with\nthe planets.\n"), w, ch) == ""
    assert "not in the request" in P.wrong(note("The one with\nthe planets.\n", worded=False), w, ch)
    assert "to the letter" in P.wrong(note("The one with the planets."), w, ch)
    assert "too long" in P.wrong(note("The planets. " * 30), w, ch)
    only = note("The one with\nthe planets.\n")
    del only.inputs[0]
    assert "it has no input" in P.wrong(only, w, ch)


def test_a_value_that_a_script_computes_has_to_be_right_with_other_inputs_too(project):
    """A version is in some projects also written as a number: 1.3.0 is 0x010300."""
    def more(version: str) -> str:
        return f"{version} ({'x' * 4})\n{'-' * (len(version) + 7)}\nbuild 0x{''.join(f'{int(n):02}' for n in version.split('.'))}\n"

    old_release(project, "1.2.0")
    release(project, "1.3.0", more("1.3.0"))
    w = asked(project)
    good = GOOD.replace('    open("version.txt", "w").write(new)\n', '''    v = i["version"]
    code = "".join(f"{int(n):02}" for n in v.split("."))
    title = v + " (xxxx)"
    open("version.txt", "w").write(new + title + "\\n" + "-" * len(title) + "\\nbuild 0x" + code + "\\n")
''')
    ch = P.change(w)
    assert "build 0x011000" in P.wrong(written(good, other="1.10.0"), w, ch)
    right, late = P.Computed(value="0x010300", other="0x011000"), P.Computed(value="0x010300", other="0x011100")
    assert P.wrong(written(good, other="1.10.0", computed=[right]), w, ch) == ""  # the line under the longer heading is longer too
    assert "build 0x011100" in P.wrong(written(good, other="1.10.0", computed=[late]), w, ch)
    assert "written in it" in P.wrong(written(good.replace('"\\nbuild 0x" + code', '"\\nbuild 0x010300"'), other="1.10.0", computed=[right]), w, ch)
    assert "no computed value" in P.wrong(written(good, other="1.10.0", computed=[P.Computed(value="owner me", other="owner you")]), w, ch)


@pytest.mark.parametrize("line", [
    "import socket", "from os import system", "import urllib.request", "os.system('ls')", "eval('1')", "subprocess.Popen(['ls'])", "subprocess.run('ls', shell=True)",
    "subprocess.run(['curl', 'x'])", "subprocess.run(['make'])", "subprocess.run(['git', 'push'])", "subprocess.run([name, 'x'])", "subprocess.run(name)",
    "subprocess.run(['npm', 'publish'])", "subprocess.run(['npm', 'install'])", "subprocess.run(['python', '-c', 'x'])", "shutil.rmtree('x')",
    "open('/etc/passwd')", "open('../x')", "open('~/.ssh/id')", "().__class__", "def f(*a):\n    subprocess.run(a)\nf('curl', 'x')",
    "cmd = ['git', 'push']\nsubprocess.run(cmd)", "for c in (['ls'], ['git', 'push']):\n    subprocess.run(c)"])
def test_what_a_script_may_not_do(line):
    assert P.unsafe(f"import os, subprocess, shutil\n{line}", ["npm run build", "git push"])


@pytest.mark.parametrize("line", [
    "subprocess.run(['git', 'commit', '-m', f'x'])", "subprocess.run([sys.executable, '-m', 'pytest'])", "subprocess.run(['npm', 'run', 'build'])",
    "subprocess.run(['npm', 'install', '--package-lock-only'])", "def git(*a):\n    subprocess.run(['git', *a], check=True)\ngit('add', '-A')",
    "def run(cmd):\n    subprocess.run(cmd)\nrun(['git', 'add', '-A'])", "x = 'a/b'.split('/')"])
def test_what_a_script_may_do(line):
    assert P.unsafe(f"import subprocess, sys\n{line}", ["cd web && npm run build"]) == ""


def job(project: Path, script: str) -> P.ProjectJob:
    return P.ProjectJob("j", "", str(project), {"version": {"description": "the version", "example": "1.3.0"}}, script)


def test_a_run_that_fails_leaves_the_project_as_it_was(project):
    release(project, "1.3.0")
    before = sh(project, "log", "--format=%H"), sh(project, "for-each-ref")
    bad = GOOD.replace("    print(", "    open('left.txt', 'w').write('x')\n    subprocess.run(['git', 'checkout', '-qb', 'half'])\n    sys.exit('the tests failed')\n    print(")
    with pytest.raises(P.ProjectJobError, match="(?s)the tests failed.*as it was before"):
        P.run(job(project, bad), {"version": "1.4.0"}, project)
    assert (sh(project, "log", "--format=%H"), sh(project, "for-each-ref")) == before
    assert sh(project, "status", "--porcelain") == "" and sh(project, "branch", "--show-current").strip() == "main"


def test_work_that_is_not_committed_is_never_touched(project):
    release(project, "1.3.0")
    (project / "other.txt").write_text("half done\n")
    with pytest.raises(P.ProjectJobError, match="not committed"):
        P.run(job(project, GOOD), {"version": "1.4.0"}, project)
    assert (project / "other.txt").read_text() == "half done\n"


def test_a_line_of_a_list_is_a_value_and_an_option_is_not(project):
    assert P.values_of(job(project, GOOD), {"version": "- Fixed a crash"}) == {"version": "- Fixed a crash"}
    old_release(project, "1.2.0")
    release(project, "1.3.0")
    made = written(GOOD)
    made.inputs[0].other = "--force"
    assert "cannot be '--force'" in P.wrong(made, asked(project), P.change(asked(project)))


@pytest.mark.parametrize("given", [{}, {"version": ""}, {"version": "1", "x": "2"}, {"version": "--force"}, {"version": "../x"}])
def test_inputs_are_checked_before_anything_is_done(project, given):
    with pytest.raises(P.ProjectJobError):
        P.values_of(job(project, GOOD), given)


def test_a_branch_that_the_agent_made_is_part_of_the_job(project):
    old_release(project, "1.2.0")
    sh(project, "checkout", "-qb", "release/1.3.0")
    release(project, "1.3.0")
    w = asked(project, commands=("git checkout -b release/1.3.0",))
    ch = P.change(w)
    assert (ch.before, ch.branch) == ("main", "release/1.3.0")
    assert "the branch is" in P.wrong(written(), w, ch)
    made = GOOD.replace("    subprocess.run([\"git\", \"commit\"", "    subprocess.run([\"git\", \"checkout\", \"-qb\", \"release/\" + i[\"version\"]])\n    subprocess.run([\"git\", \"commit\"")
    assert P.wrong(written(made), w, ch) == ""


def test_a_script_has_to_work_on_top_of_what_the_agent_did(project):
    """A release script that knows only the form of the heading from before would stop at the next release."""
    (project / "news.txt").write_text("1.2.0\nold news\n")
    old_release(project, "1.2.0")
    (project / "news.txt").write_text("1.3.0 (new)\n1.2.0\nold news\n")
    release(project, "1.3.0")
    made = GOOD.replace("    open(\"version.txt\", \"w\")", """    news = open("news.txt").read()
    if not re.match(HEAD, news):
        sys.exit("news.txt does not begin with a version")
    open("news.txt", "w").write(i["version"] + " (new)\\n" + news)
    open("version.txt", "w")""")
    w = asked(project)
    ch = P.change(w)
    why = P.wrong(written(made.replace("HEAD", r'r"[\d.]+\n"')), w, ch)
    assert "on top of this change" in why and "does not begin with a version" in why
    assert P.wrong(written(made.replace("HEAD", r'r"[\d.]+( \(new\))?\n"')), w, ch) == ""
    silent = made.replace("HEAD", '""').replace('i["version"] + " (new)', '("x" if "(new" in news else i["version"]) + " (new)')
    assert "news.txt has no line '2.0.0 (new)'" in P.wrong(written(silent), w, ch)


async def test_what_has_to_happen_in_between_is_said_to_the_agent(project):
    old_release(project, "1.2.0")
    (project / "news.txt").write_text("Unreleased\n")
    sh(project, "add", "-A")
    sh(project, "commit", "-qm", "News")
    (project / "news.txt").write_text("1.3.0\n")
    release(project, "1.3.0")
    made = GOOD.replace("    open(\"version.txt\", \"w\")", """    if open("news.txt").read() != "Unreleased\\n":
        sys.exit("news.txt has no Unreleased")
    open("news.txt", "w").write(i["version"] + "\\n")
    open("version.txt", "w")""")
    ch = P.change(asked(project))
    assert "news.txt has no Unreleased" in P.wrong(written(made), asked(project), ch)
    job = await P.learn(asked(project), reader(written(made, between="Open a section Unreleased in news.txt")), lambda _: None)
    assert job.description == "Releases it. It stops when this has not been done before: Open a section Unreleased in news.txt."


def test_a_branch_that_you_changed_to_just_before_is_not_part_of_the_job(project):
    old_release(project, "1.2.0")
    sh(project, "checkout", "-qb", "work")
    release(project, "1.3.0")
    ch = P.change(asked(project))
    assert (ch.before, ch.branch) == ("work", "work")
    assert P.wrong(written(), asked(project), ch) == ""


def test_a_hash_follows_from_the_values_but_has_to_be_right_with_the_same_ones(project):
    import hashlib

    digest = lambda v: hashlib.sha256(v.encode()).hexdigest()  # noqa: E731
    old_release(project, "1.2.0")
    release(project, "1.3.0", digest("1.3.0") + " 2027-01-01T10:00:00Z\n")
    w, ch = asked(project), P.change(asked(project))
    script = GOOD.replace('"w").write(new)', '"w").write(new + "HASH 2028-02-02T11:11:11Z\\n")')
    assert P.wrong(written(script.replace("HASH", digest("1.3.0"))), w, ch) == ""
    assert "with the same inputs" in P.wrong(written(script.replace("HASH", digest("x"))), w, ch)


def test_keys_do_not_reach_a_script(project, monkeypatch):
    monkeypatch.setenv("SOME_API_KEY", "k")
    monkeypatch.setenv("GIT_CONFIG_COUNT", "1")
    monkeypatch.setenv("GIT_AUTHOR_NAME", "someone else")
    env = P._env(project)
    assert env["GIT_AUTHOR_NAME"] == "someone else"  # the commit is made in the name that you set
    assert "SOME_API_KEY" not in env and "GIT_CONFIG_COUNT" not in env and env["GIT_TERMINAL_PROMPT"] == "0"


def test_a_script_that_was_escaped_twice_is_read():
    assert P.Written(again=True, script='import json\\nprint(\\"x\\\\n\\")\\n').script == 'import json\nprint("x\\n")\n'


# with watch


def session(folder: Path, d: Path, version: str, after: str = "") -> Path:
    at = lambda s: datetime.fromtimestamp(time.time() + s, UTC).isoformat()  # noqa: E731
    rows = [{"type": "user", "cwd": str(d), "timestamp": at(-3), "message": {"content": f"Release version {version}"}},
            {"type": "assistant", "timestamp": at(-1), "message": {"stop_reason": "tool_use", "content": [
                {"type": "tool_use", "id": "1", "name": "Bash", "input": {"command": f"git commit -am 'Release {version}'"}}]}},
            {"type": "user", "cwd": str(d), "timestamp": at(0), "message": {"content": [{"type": "tool_result", "tool_use_id": "1", "content": "ok"}]}},
            {"type": "assistant", "timestamp": at(1), "message": {"stop_reason": "end_turn", "content": [{"type": "text", "text": "Released."}]}}]
    if after:
        rows.append({"type": "user", "cwd": str(d), "timestamp": at(2), "message": {"content": after}})
    file = folder / "projects" / "demo" / "s1.jsonl"
    file.parent.mkdir(parents=True)
    file.write_text("\n".join(json.dumps(r) for r in rows))
    return file


@pytest.mark.parametrize(("earlier", "answers", "learned"), [(True, 1, ["release-version"]), (False, 0, [])])
async def test_watch_learns_it_once_and_asks_no_model_for_a_first(project, tmp_path, monkeypatch, earlier, answers, learned):
    if earlier:
        old_release(project, "1.2.0")
    release(project, "1.3.0")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    session(tmp_path / "claude", project, "1.3.0")
    ask = reader(written())
    ask.spent = SimpleNamespace(usd=0.004)
    monkeypatch.setattr(watch, "Reader", lambda: ask)
    assert [j.name for j in await watch.look(time.time() - 60, 1)] == learned
    assert len(ask.texts) == answers
    assert await watch.look(time.time() - 60, 1) == [] and len(ask.texts) == answers


async def test_the_server_offers_it_in_its_own_project_only(project, tmp_path, monkeypatch):
    from fastmcp import Client

    release(project, "1.3.0")
    P.save(job(project, GOOD))
    monkeypatch.setattr(watch, "learn_apart", lambda: SimpleNamespace(stdin=SimpleNamespace(close=lambda: None)))
    monkeypatch.chdir(tmp_path)
    async with Client(watch.server()) as client:
        assert await client.list_tools() == []
    monkeypatch.chdir(project)
    async with Client(watch.server()) as client:
        tool, = await client.list_tools()
        assert "sends nothing away" in tool.description
        said = await client.call_tool("j", {"version": "1.4.0"})
        assert "Released 1.4.0" in said.content[0].text
        (project / "version.txt").write_text("gone\n")
        sh(project, "commit", "-qam", "x")
        with pytest.raises(Exception, match="(?s)no version in version.txt.*Do it yourself"):
            await client.call_tool("j", {"version": "1.5.0"})


def test_the_command_line_knows_it(project, monkeypatch):
    from typer.testing import CliRunner

    from nightskill import cli

    release(project, "1.3.0")
    P.save(job(project, GOOD))
    call = lambda *a: CliRunner().invoke(cli.app, list(a), env={"COLUMNS": "200"})  # noqa: E731
    assert "demo" in call("job", "list").output
    assert "Release " in call("job", "show", "j").output
    assert "git" in call("run", "j", "version=1.4.0", "--dry-run").output and "1.4.0" not in sh(project, "tag")
    done = call("run", "j", "version=1.4.0")  # from any folder
    assert done.exit_code == 0 and "no model" in done.output and "1.4.0" in sh(project, "tag")
    assert call("run", "j").exit_code != 0
    assert call("job", "delete", "j").exit_code == 0 and P.load("j") is None


def test_a_value_is_found_in_the_ways_it_is_written():
    got = P.swap("add-home-welcome-text, home.welcome, home_welcome, HOME.WELCOME, homewelcome", {"key": "home.welcome"}, {"key": "nav.back"})
    assert got == "add-nav-back-text, nav.back, nav_back, NAV.BACK, homewelcome"


@pytest.mark.parametrize("how", ["pth", "finder"])
def test_a_copy_runs_its_own_code_after_an_editable_install(project, how):
    site = project / ".venv/lib/python3.12/site-packages"
    site.mkdir(parents=True)
    (project / "src/demo").mkdir(parents=True)
    (project / "src/demo/__init__.py").write_text("")
    (project / ".git/info/exclude").write_text(".venv\n")
    sh(project, "add", "-A")
    sh(project, "commit", "-qm", "The package")
    if how == "pth":
        (site / "demo.pth").write_text(f"import something\n{project / 'src'}\n/usr/lib\n{site}\n")
    else:
        (site / "__editable___demo_finder.py").write_text(f"MAPPING: dict = {{'demo': {str(project / 'src/demo')!r}}}\nNAMESPACES: dict = {{}}\n")
    old_release(project, "1.2.0")
    assert P._own_code(project) == []
    release(project, "1.3.0")
    d = P.copy(P.change(asked(project)))
    try:
        assert P._own_code(d) == [str(d / "src")] and P._env(d)["PYTHONPATH"] == str(d / "src")
    finally:
        P.drop(d)
