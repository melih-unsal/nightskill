import json
import shutil
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import unquote

import pytest
from typer.testing import CliRunner

from nightskill import badge, hub
from nightskill.cli import app as cli

ROOT = Path(__file__).resolve().parent.parent


def _app(tmp_path: Path, n: int = 3) -> Path:
    d = tmp_path / "outputs" / "notes"
    (d / "mcp_server").mkdir(parents=True)
    specs = {f"notes_t{i}": {"name": f"notes_t{i}", "description": "x"} for i in range(n)}
    (d / "mcp_server" / "tool_specs.json").write_text(json.dumps(specs))
    (d / "mcp_server" / "server.py").write_text("APP = {}\n")
    return d


def test_the_badge_counts_the_tools_and_is_a_shields_endpoint(tmp_path):
    d = _app(tmp_path, 3)
    assert badge.message(d) == "3 tools"
    assert badge.message(_app(tmp_path / "one", 1)) == "1 tool"
    data = badge.endpoint(d)
    assert data == {"schemaVersion": 1, "label": "learned by nightskill", "message": "3 tools",
                    "color": badge.COLOR, "labelColor": badge.LABEL_COLOR}


def test_write_makes_a_valid_svg_and_the_json(tmp_path):
    d = _app(tmp_path, 12)
    svg_path, json_path = badge.write(d)
    root = ET.fromstring(svg_path.read_text())
    assert root.tag.endswith("svg") and root.get("aria-label") == "learned by nightskill: 12 tools"
    texts = [t.text for t in root.iter("{http://www.w3.org/2000/svg}text")]
    assert texts.count("learned by nightskill") == 2 and texts.count("12 tools") == 2
    # the message box starts where the label box ends, and the whole badge is as wide as both
    rects = [r for r in root.iter("{http://www.w3.org/2000/svg}rect") if r.get("fill", "").startswith("#")]
    label_w, msg_x = int(rects[1].get("width")), int(rects[2].get("x"))
    assert label_w == msg_x and int(root.get("width")) == label_w + int(rects[2].get("width"))
    assert json.loads(json_path.read_text())["message"] == "12 tools"


def test_text_is_escaped_in_the_svg():
    root = ET.fromstring(badge.svg("a<b", "c&d"))
    assert root.get("aria-label") == "a<b: c&d"


def test_a_hub_app_gets_a_live_badge_that_links_to_its_page(tmp_path):
    d = _app(tmp_path)
    md = badge.snippet("notes", d, in_hub=True)
    assert md.startswith("[![learned by nightskill: 3 tools](https://img.shields.io/endpoint?url=")
    assert unquote(md.split("url=")[1].split(")")[0]) == f"{hub.RAW}/notes/badge.json"
    assert md.endswith(f"({badge.REPO_URL}/tree/main/outputs/notes)")


def test_any_other_app_gets_a_static_badge(tmp_path):
    d = _app(tmp_path)
    image, link = badge.urls("notes", d, in_hub=False)
    assert image == f"https://img.shields.io/badge/learned%20by%20nightskill-3%20tools-{badge.COLOR}"
    assert link == badge.REPO_URL
    html = badge.snippet("notes", d, False, "html")
    assert html == f'<a href="{badge.REPO_URL}"><img src="{image}" alt="learned by nightskill: 3 tools"></a>'
    assert badge.snippet("notes", d, False, "rst").splitlines() == [
        f".. image:: {image}", f"   :target: {badge.REPO_URL}", "   :alt: learned by nightskill: 3 tools"]
    with pytest.raises(ValueError):
        badge.snippet("notes", d, False, "bbcode")


def test_dashes_in_a_static_badge_are_escaped_for_shields():
    assert badge._static_part("a-b_c d") == "a--b__c%20d"


def test_every_hub_app_has_a_current_badge():
    for e in json.loads((ROOT / "outputs" / hub.INDEX).read_text())["apps"]:
        d = ROOT / "outputs" / e["name"]
        assert json.loads((d / "badge.json").read_text()) == badge.endpoint(d)  # run scripts/build_hub.py
        assert "badge.json" in e["files"] and "badge.svg" in e["files"]


def test_rendering_a_server_writes_its_badge(tmp_path):
    from nightskill.generation.render import render_server
    from nightskill.generation.specs import ToolSpec

    tool = ToolSpec(name="notes_add", description="Add a note", params=[], steps=[], returns="the note")
    app = {"name": "notes", "title": "Notes", "kind": "desktop", "launch": "notes", "process": "notes"}
    render_server(app, [tool], "run1", tmp_path / "notes")
    assert json.loads((tmp_path / "notes" / "badge.json").read_text())["message"] == "1 tool"


def test_the_cli_writes_the_badge_and_prints_the_snippet(tmp_path, monkeypatch):
    out = tmp_path / "outputs"
    shutil.copytree(ROOT / "outputs" / "todo", out / "todo", ignore=shutil.ignore_patterns("__pycache__", "badge.*"))
    from nightskill import approvals

    monkeypatch.setattr(approvals, "server_dirs", lambda: [out / "todo" / "mcp_server"])
    monkeypatch.setattr(hub, "load_index", lambda: {"apps": []})
    r = CliRunner().invoke(cli, ["badge", "todo"])
    assert r.exit_code == 0, r.output
    assert (out / "todo" / "badge.svg").exists() and (out / "todo" / "badge.json").exists()
    assert "https://img.shields.io/badge/learned%20by%20nightskill-6%20tools-" in r.output
    assert "nightskill hub publish todo" in r.output

    monkeypatch.setattr(hub, "load_index", lambda: {"apps": [{"name": "todo"}]})
    r = CliRunner().invoke(cli, ["badge", "todo", "--format", "html"])
    assert r.exit_code == 0 and '<a href="https://github.com/melih-unsal/nightskill/tree/main/outputs/todo">' in r.output

    r = CliRunner().invoke(cli, ["badge", "todo", "--format", "bbcode"])
    assert r.exit_code == 2 and "markdown, html, rst" in r.output
