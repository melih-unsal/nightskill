"""The skill hub: the index of learned apps in outputs/, and `nightskill install APP` from it."""

import json
import shutil
from pathlib import Path

from typer.testing import CliRunner

from nightskill import hub
from nightskill.cli import app as cli

ROOT = Path(__file__).resolve().parent.parent


def _outputs(tmp_path: Path) -> Path:
    out = tmp_path / "outputs"
    shutil.copytree(ROOT / "outputs" / "calculator", out / "calculator",
                    ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    (out / hub.INDEX).write_text(json.dumps(hub.build_index(out)))
    return out


def test_the_index_lists_each_app_with_its_verified_tools_and_files(tmp_path):
    index = json.loads((_outputs(tmp_path) / hub.INDEX).read_text())
    [e] = index["apps"]
    assert e["name"] == "calculator" and e["title"] == "Galculator" and e["platform"] == "linux"
    specs = json.loads((ROOT / "outputs/calculator/mcp_server/tool_specs.json").read_text())
    assert [t["name"] for t in e["tools"]] == list(specs)
    assert "mcp_server/server.py" in e["files"] and "report.md" in e["files"]
    assert not any("__pycache__" in f for f in e["files"])
    assert e["cost_usd"] > 0 and e["screens"] > 0


def test_the_committed_index_matches_the_outputs():
    index = json.loads((ROOT / "outputs" / hub.INDEX).read_text())
    on_disk = {p.name for p in (ROOT / "outputs").iterdir() if (p / "mcp_server" / "tool_specs.json").exists()}
    assert {e["name"] for e in index["apps"]} == on_disk  # run scripts/build_hub.py after adding an app
    for e in index["apps"]:
        assert all((ROOT / "outputs" / e["name"] / f).exists() for f in e["files"])


def test_install_copies_the_skills_and_prints_the_mcp_command(tmp_path, monkeypatch):
    out = _outputs(tmp_path)
    monkeypatch.setattr(hub, "repo_outputs", lambda: out)
    skills = tmp_path / "home" / ".claude" / "skills"
    monkeypatch.setenv("NIGHTSKILL_CLAUDE_SKILLS_DIR", str(skills))
    monkeypatch.setenv("PATH", str(tmp_path))  # no `claude` CLI: the command is printed, not run
    res = CliRunner().invoke(cli, ["install", "calculator", "--agent", "claude", "--yes"])
    assert res.exit_code == 0, res.output
    assert (skills / "calculator-add" / "SKILL.md").exists()
    assert "claude mcp add nightskill-calculator" in res.output
    assert "nightskill daemon" in res.output


def test_an_unknown_app_names_the_ones_in_the_hub(tmp_path, monkeypatch):
    out = _outputs(tmp_path)
    monkeypatch.setattr(hub, "repo_outputs", lambda: out)
    res = CliRunner().invoke(cli, ["install", "photoshop", "--yes"])
    assert res.exit_code == 2 and "calculator" in res.output
