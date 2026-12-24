"""`nightskill export APP --as clawhub`: one skill folder per app, ready for ClawHub, with everything it needs declared."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

import pytest
import yaml
from typer.testing import CliRunner

from nightskill import export as E
from nightskill.cli import app as cli
from nightskill.generation import app_skill, clawhub

OUTPUTS = Path(__file__).resolve().parent.parent / "outputs"
PACKAGES = ["homebank", "gimp-2-10", "libreoffice-writer", "libreoffice-calc"]


def parts(folder: Path) -> tuple[dict, str]:
    _, head, body = (folder / "SKILL.md").read_text().split("---\n", 2)
    return yaml.safe_load(head), body


@pytest.mark.parametrize("app", PACKAGES)
def test_the_folder_follows_the_skill_format(app, tmp_path) -> None:
    [(fmt, folder)] = E.export(OUTPUTS / app, ["clawhub"], tmp_path)
    assert fmt == "clawhub"
    assert [str(p.relative_to(folder)) for p in folder.rglob("*")] == ["SKILL.md"]  # no code, no downloads
    head, body = parts(folder)
    assert head["name"] == folder.name and re.fullmatch(r"[a-z0-9-]{1,64}", head["name"])
    assert re.fullmatch(r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)", head["version"])
    needs = head["metadata"]["openclaw"]
    assert needs["homepage"] == clawhub.HOMEPAGE
    assert {"nightskill", "Xvfb", "xdotool", "dbus-launch"} < set(needs["requires"]["bins"])
    count = len(app_skill.specs_of(OUTPUTS / app))
    assert f"{count} tools" in body and "tested on the real app" in body and "Last verified: 20" in body
    assert f"nightskill install {app} --agent openclaw" in body
    everything = (folder / "SKILL.md").read_text()
    assert not re.search(r"\b(safe|secure|safely|securely)\b", everything, re.I)
    assert not re.search(r"curl|wget|\|\s*(ba)?sh\b|licen[sc]e", everything, re.I)
    assert not re.search(r"\$\{?[A-Z_]{3,}", everything)  # an environment variable would have to be declared


def test_the_program_of_the_app_is_declared() -> None:
    bins = {a: clawhub.programs(app_skill.app_of(OUTPUTS / a))[1] for a in PACKAGES}
    assert bins == {"homebank": "homebank", "gimp-2-10": "gimp-2.10", "libreoffice-writer": "libreoffice",
                    "libreoffice-calc": "libreoffice"}


def test_a_web_app_needs_only_nightskill(tmp_path) -> None:
    head, body = parts(clawhub.write(OUTPUTS / "todo", tmp_path))
    assert head["metadata"]["openclaw"]["requires"] == {"bins": ["nightskill"]} and "os" not in head["metadata"]["openclaw"]
    assert "apt install" not in body


def test_newly_verified_tools_are_a_newer_version() -> None:
    assert clawhub.version("2026-12-04") == "2026.12.4"
    assert clawhub.version("") == "0.0.1"


def test_a_key_in_a_description_keeps_the_folder_from_being_written(tmp_path) -> None:
    app = tmp_path / "todo"
    shutil.copytree(OUTPUTS / "todo", app, ignore=shutil.ignore_patterns("__pycache__"))
    path = app / "mcp_server" / "tool_specs.json"
    specs = json.loads(path.read_text())
    next(iter(specs.values()))["description"] = "Add a task with gh" + "p_" + "a" * 36
    path.write_text(json.dumps(specs))
    with pytest.raises(E.ExportError, match="holds a GitHub token"):
        E.export(app, ["clawhub"], tmp_path / "out")
    assert not list((tmp_path / "out" / "clawhub").iterdir())


def test_the_command(tmp_path) -> None:
    done = CliRunner().invoke(cli, ["export", "todo", "--as", "clawhub", "--out", str(tmp_path)])
    assert done.exit_code == 0, done.output
    assert (tmp_path / "clawhub" / "nightskill-todo" / "SKILL.md").exists()
