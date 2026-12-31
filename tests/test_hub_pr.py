"""scripts/check_hub_pr.py: a shared app is checked without running anything of it."""

from __future__ import annotations

import importlib.util
import json
import shutil
from pathlib import Path

import pytest
import yaml

from nightskill import hub

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_hub_pr", ROOT / "scripts" / "check_hub_pr.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)


def write_index(root: Path) -> None:
    apps = yaml.safe_load((root / "config" / "apps.yaml").read_text())["apps"]
    (root / "outputs" / hub.INDEX).write_text(json.dumps(hub.build_index(root / "outputs", apps)))


@pytest.fixture
def repo(tmp_path: Path) -> tuple[Path, Path]:
    """(main with one app, a pull request that adds gedit)."""
    base = tmp_path / "base"
    (base / "config").mkdir(parents=True)
    shutil.copy(ROOT / "config" / "apps.yaml", base / "config")
    (base / "README.md").write_text("hello\n")
    hub.stage(ROOT / "outputs" / "todo", base / "outputs" / "todo")
    write_index(base)
    pr = tmp_path / "pr"
    shutil.copytree(base, pr)
    hub.stage(ROOT / "outputs" / "gedit", pr / "outputs" / "gedit")
    write_index(pr)
    return base, pr


def test_a_shared_app_passes_and_a_person_gets_its_commands_and_words_to_read(repo) -> None:
    problems, summary = C.run(*repo, fork=True)
    assert problems == []
    assert "gedit: 3 tools" in summary and "launch: gedit" in summary and "gedit_write_text:" in summary
    assert "todo" not in summary


def test_a_changed_program_is_refused(repo) -> None:
    base, pr = repo
    server = pr / "outputs" / "gedit" / "mcp_server" / "ns_runtime.py"
    server.write_text(server.read_text() + "\nimport os\n")
    write_index(pr)
    problems, _ = C.run(base, pr, fork=True)
    assert problems and all("ns_runtime.py" in p for p in problems)


@pytest.mark.parametrize("name, words", [("setup.sh", "not a file of an app"), ("mcp_server/tests/conftest.py", "conftest.py")])
def test_a_file_that_is_no_part_of_an_app_is_refused(repo, name: str, words: str) -> None:
    base, pr = repo
    (pr / "outputs" / "gedit" / name).write_text("print(1)\n")
    assert any(words in p for p in C.run(base, pr, fork=True)[0])


def test_a_link_out_of_the_folder_is_refused_and_not_read(repo) -> None:
    base, pr = repo
    (pr / "outputs" / "gedit" / "notes.md").symlink_to("/etc/passwd")
    problems, summary = C.run(base, pr, fork=True)
    assert problems == ["outputs/gedit: notes.md is a link"]
    assert "root:" not in summary


def test_a_key_in_a_report_is_refused(repo) -> None:
    base, pr = repo
    report = pr / "outputs" / "gedit" / "report.md"
    report.write_text(report.read_text() + "\nsk-ant-" + "a1B2" * 12 + "\n")
    assert any("report.md holds" in p for p in C.run(base, pr, fork=True)[0])


def test_from_a_fork_the_rest_of_the_repository_and_the_index_must_be_right(repo) -> None:
    base, pr = repo
    (pr / "README.md").write_text("mine\n")
    problems, _ = C.run(base, pr, fork=True)
    assert problems == ["README.md is not a part of the app: send it as a pull request of its own"]
    assert C.run(base, pr, fork=False)[0] == []
    (pr / "README.md").write_text("hello\n")
    index = json.loads((pr / "outputs" / hub.INDEX).read_text())
    index["apps"][0]["sha256"]["report.md"] = "0" * 64
    (pr / "outputs" / hub.INDEX).write_text(json.dumps(index))
    assert "does not match the apps" in C.run(base, pr, fork=True)[0][0]


def test_an_app_that_a_fork_removes_is_a_problem(repo) -> None:
    base, pr = repo
    shutil.rmtree(pr / "outputs" / "todo")
    write_index(pr)
    assert "outputs/todo is gone" in C.run(base, pr, fork=True)[0]
