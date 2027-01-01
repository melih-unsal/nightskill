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


def test_the_numbers_of_the_project_jobs_are_those_of_the_runs():
    file = json.loads((RUNS / "project-jobs.json").read_text(encoding="utf-8"))
    said, runs = file["summary"], file["runs"]
    for side, means in said["mean"].items():
        mine = [r for r in runs if r["arm"] == side]
        assert len(mine) == said["runs_per_side"][side] == 24 and sum(r["ok"] for r in mine) == said["right"][side]
        for field, mean in means.items():
            assert sum(r[field] for r in mine) / 24 == pytest.approx(mean, abs=0.5 if field == "tokens" else 0.001)
    page = (ROOT / "docs" / "jobs.md").read_text(encoding="utf-8")
    for side in said["mean"]:
        assert f"{round(said['mean'][side]['tokens']):,}" in page, side
        assert f"{said['right'][side]} of 24" in page, side
    assert f"{said['job_was_called']} of 24" in page
    for other in ("plain", "claude-md"):
        less = round(-100 * said["nightskill_against"][f"{other}: tokens"]["change"])
        assert f"{less}% fewer" in page
        if other == "plain":
            assert f"{less}% fewer" in (ROOT / "README.md").read_text(encoding="utf-8")
    often = [r["like_an_earlier_one"] / r["commits"] for r in file["how_often"]]
    assert f"{round(100 * min(often))}% to {round(100 * max(often))}%" in page
