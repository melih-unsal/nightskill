"""The skill hub: the index of learned apps in outputs/, and `nightskill install APP` from it."""

import hashlib
import json
import shutil
from pathlib import Path

import httpx
import pytest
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
    assert "claude mcp add -s user nightskill-calculator" in res.output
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

                def json(self): return {"ok": True}
            return R()

    monkeypatch.setattr(ns_runtime, "_client", FakeClient)
    monkeypatch.setattr(ns_runtime, "health", lambda url=None: {"slot": 1, "platform": "linux", "app": None})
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
    assert ns_runtime._read({"source": "items"}, {}) == '["ADD CUSTOMER", "Ada Lovelace London Active"]'
    monkeypatch.setattr(ns_runtime, "snapshot", lambda: {"elements": els[2:]})
    assert ns_runtime._read({"source": "items"}, {}) == '["Lead"]'  # a page that is only a menu reads as the menu


def test_reads_return_records_not_page_text(monkeypatch) -> None:
    import json

    from nightskill.runtime import ns_runtime

    snap = {
        "window_title": "Ada Lovelace | Acme CRM",
        "texts": ["WELCOME, DEMO. VIEW SITE / CHANGE PASSWORD"],
        "messages": ["The customer was changed successfully."],
        "tables": [{"columns": ["", "Name", "Email", "Status"],
                    "rows": [["", "Ada Lovelace", "ada@example.com", "Active"],
                             ["", "Alan Turing", "alan@example.com", "Lead"]]},
                   {"columns": ["Recent actions"], "rows": [["Changed Ada"]]}],
        "elements": [{"role": "textbox", "name": "Name", "value": "Ada Lovelace", "path": "main/form0/input0"},
                     {"role": "combobox", "name": "Status", "value": "Active", "path": "main/form0/select1"},
                     {"role": "checkbox", "name": "VIP", "states": ["checked"], "path": "main/form0/input2"},
                     {"role": "textbox", "name": "Search", "value": "", "path": "div1/nav0/input0"}],
    }
    monkeypatch.setattr(ns_runtime.time, "sleep", lambda s: None)
    monkeypatch.setattr(ns_runtime, "snapshot", lambda: snap)
    rows = json.loads(ns_runtime._read({"source": "rows"}, {}))
    assert rows == [{"name": "Ada Lovelace", "email": "ada@example.com", "status": "Active"},
                    {"name": "Alan Turing", "email": "alan@example.com", "status": "Lead"}]
    assert json.loads(ns_runtime._read({"source": "items"}, {})) == rows  # a data table reads as its records
    assert json.loads(ns_runtime._read({"source": "fields"}, {})) == {"Name": "Ada Lovelace", "Status": "Active", "VIP": True}
    page = json.loads(ns_runtime._read({"source": "page"}, {}))
    assert page["messages"] == ["The customer was changed successfully."] and page["rows"] == rows
    assert "WELCOME" not in json.dumps(page)


def test_install_needs_only_nightskill_the_server_needs_are_installed(tmp_path, monkeypatch):
    import subprocess

    out = _outputs(tmp_path)
    assert hub.server_needs(out / "calculator") == ["fastmcp>=2.10", "httpx>=0.27"]  # not its test runner
    monkeypatch.setattr(hub, "repo_outputs", lambda: out)
    monkeypatch.setenv("NIGHTSKILL_CLAUDE_SKILLS_DIR", str(tmp_path / "skills"))
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setattr(hub, "missing_needs", lambda needs: [n for n in needs if n.startswith("fastmcp")])
    ran = []
    monkeypatch.setattr(subprocess, "run", lambda cmd, **k: ran.append(cmd) or subprocess.CompletedProcess(cmd, 0, "", ""))
    res = CliRunner().invoke(cli, ["install", "calculator", "--agent", "claude", "--yes"])
    assert res.exit_code == 0, res.output
    assert ran and ran[0][1:] == ["-m", "pip", "install", "fastmcp>=2.10"] and "installed fastmcp>=2.10" in res.output
    assert "pip install -r" not in res.output


def test_the_docs_hub_page_lists_every_app_with_who_taught_it():
    import importlib.util

    spec = importlib.util.spec_from_file_location("hub_page", ROOT / "docs" / "hooks" / "hub_page.py")
    page_mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(page_mod)
    index = json.loads((ROOT / "outputs" / hub.INDEX).read_text())
    index["apps"][0]["tools"][0]["by"] = ["ada"]  # a contributor whose pull request added one tool
    text = page_mod.page(index)
    assert text.count('class="ns-hub-card"') == len(index["apps"])
    for e in index["apps"]:
        assert f"nightskill install {e['name']} --agent claude" in text
    assert '<a href="https://github.com/ada"' in text and "by @ada" in text
    assert "is%3Amerged+author%3Aada" in text and "| [@melih-unsal](https://github.com/melih-unsal) |" in text
    assert text.isascii(), "basic characters only"


# downloads --------------------------------------------------------------------------------------------------------


def _site(monkeypatch, answers: list, pages: bytes | None = None) -> tuple[httpx.Client, list[float]]:
    """GitHub gives these answers one after the other, the docs site has the file (`pages`) or not. And the waits in between."""
    waits: list[float] = []
    monkeypatch.setattr(hub.time, "sleep", waits.append)

    def answer(request: httpx.Request) -> httpx.Response:
        if str(request.url).startswith(hub.PAGES):
            return httpx.Response(404) if pages is None else httpx.Response(200, content=pages)
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a

    return httpx.Client(transport=httpx.MockTransport(answer)), waits


SHA = hashlib.sha256(b"x").hexdigest()


def test_a_busy_github_is_given_time(monkeypatch, capsys) -> None:
    """Its CDN answers "503, try again after 0 seconds": asked five times at once, it was as busy the fifth time."""
    busy = [httpx.Response(503, headers={"retry-after": "0"}) for _ in range(4)]
    c, waits = _site(monkeypatch, [*busy, httpx.Response(200, content=b"{}")])
    assert hub._download(c, "hub.json") == b"{}"
    assert waits == [1, 2, 4, 8]
    assert capsys.readouterr().err.count("busy") == 1  # said once, not at every try


@pytest.mark.parametrize("answer", [httpx.Response(503), httpx.RemoteProtocolError("server disconnected")])
def test_when_github_is_busy_the_docs_site_has_the_file(monkeypatch, capsys, answer) -> None:
    c, waits = _site(monkeypatch, [answer], pages=b"x")
    assert hub._download(c, "todo/report.md", SHA) == b"x"
    assert waits == [] and capsys.readouterr().err == ""


def test_an_older_file_on_the_docs_site_is_not_taken(monkeypatch) -> None:
    c, waits = _site(monkeypatch, [httpx.Response(503), httpx.Response(200, content=b"x")], pages=b"older")
    assert hub._download(c, "todo/report.md", SHA) == b"x" and waits == [1]


def test_a_file_that_is_not_the_listed_one_is_refused(monkeypatch) -> None:
    c, _ = _site(monkeypatch, [httpx.Response(200, content=b"changed")], pages=b"changed too")
    with pytest.raises(ValueError, match="checksum"):
        hub._download(c, "todo/report.md", SHA)
    c, _ = _site(monkeypatch, [httpx.Response(200, content=b"newer")], pages=b"x")  # the index came from the docs site
    assert hub._download(c, "todo/report.md", SHA) == b"x"


def test_a_longer_wait_that_the_site_asks_for_is_kept(monkeypatch) -> None:
    c, waits = _site(monkeypatch, [httpx.Response(429, headers={"retry-after": "7"}), httpx.Response(200, content=b"x")])
    assert hub._download(c, "a") == b"x" and waits == [7]


def test_a_download_that_breaks_off_is_asked_for_again(monkeypatch) -> None:
    c, waits = _site(monkeypatch, [httpx.RemoteProtocolError("server disconnected"), httpx.Response(200, content=b"x")])
    assert hub._download(c, "a") == b"x" and waits == [1]


@pytest.mark.parametrize("answer,error", [(httpx.Response(404), httpx.HTTPStatusError), (httpx.ConnectError("offline"), httpx.ConnectError)])
def test_a_missing_file_or_no_internet_is_said_at_once(monkeypatch, answer, error) -> None:
    c, waits = _site(monkeypatch, [answer])
    with pytest.raises(error):
        hub._download(c, "a")
    assert waits == []


def test_a_github_that_stays_busy_is_no_bug_of_nightskill(monkeypatch) -> None:
    from nightskill.errors import explain

    c, waits = _site(monkeypatch, [httpx.Response(503) for _ in range(hub.TRIES)])
    with pytest.raises(httpx.HTTPStatusError) as e:
        hub._download(c, "hub.json")
    assert 25 <= sum(waits) <= 60
    said = explain(e.value)
    assert "raw.githubusercontent.com is busy" in str(said) and "again in a minute" in said.fix and "issue" not in said.fix


def test_the_docs_site_gets_every_file_of_the_hub_as_the_index_lists_it(tmp_path) -> None:
    import importlib.util

    spec = importlib.util.spec_from_file_location("hub_page", ROOT / "docs" / "hooks" / "hub_page.py")
    hook = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hook)
    hook.on_post_build({"site_dir": str(tmp_path)})
    assert hub.PAGES.endswith("/files")
    for e in json.loads((tmp_path / "files" / hub.INDEX).read_text())["apps"]:
        for f in e["files"]:
            assert hub.sha256(tmp_path / "files" / e["name"] / f) == e["sha256"][f], f


def test_the_programs_of_every_hub_app_are_what_this_version_writes() -> None:
    """After a change of the runtime or of a template: python scripts/build_hub.py. An app with an older runtime runs in no
    checkout, and Python that nobody can trace back to the app's data has no place in the hub."""
    for d in sorted((ROOT / "outputs").iterdir()):
        if (d / "mcp_server").is_dir():
            assert hub.not_rebuilt(d) == [], d.name
