"""The numbers in the docs are the numbers of the runs."""
import json
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
RUNS = ROOT / "reports" / "runs"
ROW = re.compile(r"^\| \[[^\]]+\]\(\S+/(outputs/[\w-]+/report\.md)\) \|.*\| \**(\d+)\** \| \$([\d.]+) \|$", re.M)


@pytest.mark.parametrize(("page", "least"), [("examples.md", 13), ("developers.md", 6)])
def test_each_cost_in_the_table_is_the_cost_in_the_report(page, least):
    rows = ROW.findall((ROOT / "docs" / page).read_text(encoding="utf-8"))
    assert len(rows) >= least
    for report, _tools, cost in rows:
        said = re.search(r"Run cost: \$([\d.]+)", (ROOT / report).read_text(encoding="utf-8"))
        assert said, report
        assert cost == f"{float(said[1]):.2f}", report


def test_each_run_file_is_named_on_the_page_and_can_be_read():
    page = (ROOT / "docs" / "numbers.md").read_text(encoding="utf-8")
    named = set(re.findall(r"reports/runs/([\w-]+\.json)", page))
    assert named == {f.name for f in RUNS.glob("*.json")}
    for name in named:
        run = json.loads((RUNS / name).read_text(encoding="utf-8"))
        assert run["what"] and run["date"] and run["log"], name


def test_each_file_of_the_repository_on_the_page_is_there():
    page = (ROOT / "docs" / "numbers.md").read_text(encoding="utf-8")
    for path in re.findall(r"nightskill/(?:blob|tree)/main/([^)\s]+)", page):
        assert (ROOT / path).exists(), path


def test_no_run_file_has_a_private_path_an_address_or_an_id():
    private = re.compile(r"/home/|/root/|/tmp/claude|[\w.+-]+@[\w-]+\.\w+|sk-ant|toolu_|session_id|[0-9a-f]{8}-[0-9a-f]{4}-")
    for file in RUNS.glob("*.json"):
        assert not private.search(file.read_text(encoding="utf-8")), file.name


def test_the_sums_and_medians_are_those_of_the_runs():
    ten = json.loads((RUNS / "ten-sessions.json").read_text(encoding="utf-8"))
    assert sum(r["tokens_together"] for r in ten["runs"]) == ten["together"]["tokens"] == 2133242
    claw = json.loads((RUNS / "openclaw.json").read_text(encoding="utf-8"))
    for side in ("alone", "with"):
        for field, median in claw["medians"][side].items():
            assert sorted(r[field] for r in claw["runs"] if r["run"].startswith(side))[1] == median
