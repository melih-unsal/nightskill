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


def test_a_web_tool_can_open_the_app_where_it_runs_for_you(monkeypatch) -> None:
    from nightskill.generation.install import mcp_setup
    from nightskill.runtime import ns_runtime

    cmd = mcp_setup("admin-panel", "claude", "/x/server.py", app_url="http://localhost:8091/admin/")
    assert "-e NIGHTSKILL_APP_URL=http://localhost:8091/admin/" in cmd and cmd.endswith("-- python /x/server.py")
    assert "NIGHTSKILL_APP_URL" not in mcp_setup("calculator", "claude", "/x/server.py")

    sent = []

    class FakeClient:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def post(self, path, json):
            sent.append(json["app"])

            class R:
                status_code = 200
            return R()

    monkeypatch.setattr(ns_runtime, "_client", FakeClient)
    monkeypatch.setattr(ns_runtime.time, "sleep", lambda s: None)
    monkeypatch.setenv("NIGHTSKILL_APP_URL", "http://localhost:8091/admin/")
    ns_runtime.launch({"name": "crm", "kind": "web", "url": "http://adminpanel:8000/admin/"}, force=True)
    ns_runtime.launch({"name": "calc", "kind": "desktop", "launch": "galculator"}, force=True)
    assert sent[0]["url"] == "http://localhost:8091/admin/" and "url" not in sent[1]


def test_reading_items_skips_filter_links_when_there_are_rows(monkeypatch) -> None:
    from nightskill.runtime import ns_runtime

    els = [{"role": "listitem", "name": "ADD CUSTOMER", "path": "main2/ul0/li0"},
           {"role": "listitem", "name": "Ada Lovelace London Active", "path": "main2/table0/tbody1/tr0"},
           {"role": "listitem", "name": "Lead", "path": "div1/nav1/details2/ul1/li1"}]
    monkeypatch.setattr(ns_runtime.time, "sleep", lambda s: None)
    monkeypatch.setattr(ns_runtime, "snapshot", lambda: {"elements": els})
    assert ns_runtime._read({"source": "items"}, {}) == "ADD CUSTOMER | Ada Lovelace London Active"
    monkeypatch.setattr(ns_runtime, "snapshot", lambda: {"elements": els[2:]})
    assert ns_runtime._read({"source": "items"}, {}) == "Lead"  # a page that is only a menu reads as the menu
