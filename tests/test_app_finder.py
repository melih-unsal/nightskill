"""App finder: free text -> an app to learn, never installing without the user's yes."""

from __future__ import annotations

from typing import Any

import pytest

from nightskill.agents import app_finder as af
from nightskill.config import load_apps_config
from nightskill.sandbox import local_apps as la

GNUMERIC_DESKTOP = """[Desktop Entry]
Type=Application
Name=Gnumeric
GenericName=Spreadsheet
Comment=Calculation, Analysis, and Visualization of Information
Exec=gnumeric %U
Categories=Office;Spreadsheet;
StartupWMClass=gnumeric
"""


def test_desktop_entries_become_launch_commands():
    e = la.parse_desktop_entry(GNUMERIC_DESKTOP, "org.gnumeric.gnumeric")
    assert e["launch"] == "gnumeric" and e["program"] == "gnumeric" and e["wm_class"] == "gnumeric"
    assert e["categories"] == ["Office", "Spreadsheet"]
    assert la.clean_exec("libreoffice --calc %U") == "libreoffice --calc"
    assert la.clean_exec('sh -c "echo 100%%" %f') == 'sh -c "echo 100%"'
    env = la.parse_desktop_entry("[Desktop Entry]\nName=X\nExec=env GDK_BACKEND=x11 xpaint %F\n", "x")
    assert env["program"] == "xpaint"
    # Hidden entries, terminal tools and links are not apps to learn.
    for extra in ("NoDisplay=true", "Terminal=true", "Type=Link"):
        assert la.parse_desktop_entry(GNUMERIC_DESKTOP + extra + "\n") is None
    assert la.parse_desktop_entry("not a desktop file") is None


def test_package_filter_keeps_apps_and_drops_libraries():
    for pkg in ("libfoo1", "gnumeric-common", "python3-gi", "gimp-data", "fonts-noto", "gnumeric-doc"):
        assert la._NOT_APPS.search(pkg), pkg
    for pkg in ("gnumeric", "libreoffice-calc", "librecad", "kolourpaint", "inkscape"):
        assert not la._NOT_APPS.search(pkg), pkg
    assert la.PACKAGE_RE.match("g++-12") and not la.PACKAGE_RE.match("rm -rf /") and not la.PACKAGE_RE.match("-o")


def test_install_refuses_bad_package_names():
    with pytest.raises(la.InstallError):
        la.apt_install("gnumeric; reboot")
    with pytest.raises(la.InstallError):
        la.deb_install("file:///etc/passwd")


class FakeSandbox:
    """Stands in for the slot daemon's /apps/* endpoints."""

    def __init__(self) -> None:
        self.installed = [la.parse_desktop_entry(
            "[Desktop Entry]\nName=Mousepad\nExec=mousepad %U\n", "org.xfce.mousepad"),
            la.parse_desktop_entry("[Desktop Entry]\nName=Paint\nGenericName=Image editor\nExec=xpaint\n", "xpaint")]
        self.calls: list[tuple[str, Any]] = []

    async def __call__(self, method: str, path: str, body: dict | None = None, **kw: Any) -> Any:
        self.calls.append((path, body))
        if path == "/apps/installed":
            return self.installed
        if path == "/apps/search":
            return [{"package": "gnumeric", "summary": "spreadsheet application for GNOME", "installed": False},
                    {"package": "gnumeric-common", "summary": "data files", "installed": False}]
        if path == "/apps/install":
            entry = la.parse_desktop_entry(GNUMERIC_DESKTOP, "org.gnumeric.gnumeric")
            self.installed.append(entry)
            return {"package": body["package"], "already_installed": False, "new_apps": [entry]}
        if path == "/apps/probe":
            return {"ok": True, "process": "gnumeric", "wm_class": "Gnumeric", "atspi_name": "gnumeric", "startup_s": 4.2}
        raise AssertionError(path)


@pytest.fixture
def world(monkeypatch, fake_llm):
    sandbox = FakeSandbox()
    monkeypatch.setattr(af, "_daemon", sandbox)
    monkeypatch.setattr(af, "invoke", fake_llm)

    async def everything_available(apps):  # noqa: ANN001
        return {n: {"available": a.get("platform", "linux") == "linux", "reason": ""} for n, a in apps.items()}

    import nightskill.sandbox.pool as pool

    monkeypatch.setattr(pool, "apps_availability", everything_available)
    # The tests find Gnumeric as an app that is not configured yet.
    real = af.load_apps_config
    monkeypatch.setattr(af, "load_apps_config", lambda: {k: v for k, v in real().items() if k != "gnumeric"})
    return sandbox, fake_llm


async def test_an_exact_name_needs_no_model_call(world):
    sandbox, llm = world
    res = await af.find("LibreOffice Calc")
    assert res.status == "found" and res.candidates[0].app_name == "libreoffice-calc"
    res = await af.find("mousepad")  # configured as texteditor, and installed: one match, the configured app
    assert res.status == "found" and res.candidates[0].source == "config"
    res = await af.find("xpaint")  # installed in the sandbox, not configured
    assert res.status == "found" and res.candidates[0].desktop_id == "xpaint"
    assert llm.calls == []
    assert all(path == "/apps/installed" for path, _ in sandbox.calls)  # searched, never installed


async def test_a_description_is_confirmed_before_use(world):
    _, llm = world
    llm.answers["app_finder"] = af.Understanding(match_key="desktop:xpaint", exact=False, note="a paint program")
    res = await af.find("something to draw pictures")
    assert res.status == "confirm" and res.message.startswith("Did you mean Paint?")
    assert res.candidates[0].install is False


async def test_a_missing_app_is_searched_in_apt_and_installed_only_on_accept(world, tmp_path):
    sandbox, llm = world
    llm.answers["app_finder"] = af.Understanding(match_key=None, search_terms=["spreadsheet"],
                                                 package_guesses=["gnumeric", "bad name!"], goal="Learn Gnumeric.")
    picks = af.Picks(picks=[af.PickItem(package="gnumeric", title="Gnumeric", reason="the GNOME spreadsheet", confidence=0.95),
                            af.PickItem(package="not-offered", title="X", confidence=0.9)])
    llm.answers["app_finder"] = _by_prompt(llm.answers["app_finder"], picks)

    res = await af.find("gnumeric")
    assert res.status == "confirm" and "Install it with apt?" in res.message
    assert [c.package for c in res.candidates] == ["gnumeric"]  # a pick apt did not offer is dropped
    search = next(body for path, body in sandbox.calls if path == "/apps/search")
    assert search == {"terms": ["spreadsheet"], "names": ["gnumeric"]}
    assert not any(path == "/apps/install" for path, _ in sandbox.calls)

    app = await af.accept(res.candidates[0])
    assert app["name"] == "gnumeric" and app["launch"] == "gnumeric" and app["process"] == "gnumeric"
    assert app["wm_class"] == "Gnumeric" and app["apt_package"] == "gnumeric" and app["goal"] == "Learn Gnumeric."
    assert "atspi_name" not in app and app["startup_timeout"] == 20
    assert load_apps_config()["gnumeric"]["launch"] == "gnumeric"


async def test_accept_never_trusts_commands_from_the_browser(world):
    forged = af.Candidate(key="desktop:xpaint", source="installed", title="Paint", desktop_id="nope")
    with pytest.raises(af.FinderError):
        await af.accept(forged)
    with pytest.raises(af.FinderError):
        await af.accept(af.Candidate(key="apt:x", source="apt", title="x", package="x; rm -rf ~", install=True))
    with pytest.raises(af.FinderError):
        await af.accept(af.Candidate(key="web:x", source="web", title="x", url="file:///etc/passwd"))


async def test_apps_that_run_in_an_interpreter_are_refused(world):
    sandbox, _ = world
    sandbox.installed.append(la.parse_desktop_entry("[Desktop Entry]\nName=Py Draw\nExec=python3 /opt/pydraw.py\n", "pydraw"))

    async def no_probe(method, path, body=None, **kw):  # noqa: ANN001
        if path == "/apps/probe":
            return {"ok": True, "process": ""}  # the probe drops interpreter names
        return await sandbox(method, path, body, **kw)

    import nightskill.agents.app_finder as mod

    mod_daemon = mod._daemon
    mod._daemon = no_probe
    try:
        with pytest.raises(af.FinderError, match="python3"):
            await af.accept(af.Candidate(key="desktop:pydraw", source="installed", title="Py Draw", desktop_id="pydraw"))
    finally:
        mod._daemon = mod_daemon


async def test_links_become_web_apps_or_packages(world, monkeypatch):
    import httpx

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith(".deb"):
            return httpx.Response(200, headers={"content-type": "application/vnd.debian.binary-package"}, content=b"!")
        if request.url.path == "/pdf":
            return httpx.Response(200, headers={"content-type": "application/pdf"}, content=b"%PDF")
        if request.url.host == "picky.example" and "text/html" not in request.headers["accept"]:
            return httpx.Response(404)  # crates.io answers like this
        return httpx.Response(200, headers={"content-type": "text/html"}, content=b"<html><title> My  Board &amp; Co </title></html>")

    real = httpx.AsyncClient
    monkeypatch.setattr(af.httpx, "AsyncClient", lambda **kw: real(transport=httpx.MockTransport(handler), **kw))
    res = await af.find("https://board.example/")
    assert res.status == "found" and res.candidates[0].title == "My Board & Co" and res.candidates[0].source == "web"
    app = await af.accept(res.candidates[0])
    assert app["kind"] == "web" and app["url"] == "https://board.example/" and app["name"] == "board"
    assert (await af.find("https://picky.example/")).status == "found"
    res = await af.find("https://example.org/tool_1.0_amd64.deb")
    assert res.status == "confirm" and res.candidates[0].install and res.candidates[0].source == "deb"
    assert (await af.find("https://example.org/pdf")).status == "not_found"


def _by_prompt(first: Any, pick: Any):  # noqa: ANN202
    """One fake for both finder prompts: the pick prompt lists apt packages."""
    def answer(messages, schema):  # noqa: ANN001, ARG001
        return pick if schema is af.Picks else first
    return answer


def test_a_web_app_is_named_after_its_site_not_its_title():
    title = "regex101: Online Regex Tester, Builder, Converter & Debugger"
    assert af.web_name("regex101.com", title) == "regex101"
    assert af.web_name("www.todomvc.com", "TodoMVC") == "todomvc"
    assert af.web_name("app.linear.app", "Linear") == "linear"
    assert af.web_name("todoapp", "Tasks") == "todoapp"
    assert af.web_name("10.0.0.7", "Grafana dashboards") == "grafana-dashboards"


def test_an_app_behind_a_login_is_named_after_the_app_not_its_login_page() -> None:
    from nightskill.agents.app_finder import app_title, web_name

    assert app_title("Event Budget Desk - Log In") == "Event Budget Desk"
    assert app_title("Sign in | Acme CRM") == "Acme CRM"
    assert app_title("regex101: build, test, and debug regex") == "regex101: build, test, and debug regex"
    assert web_name("127.0.0.1", "Event Budget Desk - Log In") == "event-budget-desk"
    assert app_title("osTicket :: Agent Login") == "osTicket"  # a real help desk's staff panel
    assert web_name("127.0.0.1", "osTicket :: Agent Login") == "osticket"
    assert app_title("Staff sign in - Payroll") == "Payroll"
    assert app_title("Agent Smith - Fan Club") == "Agent Smith - Fan Club"  # "Agent" alone is not a login


def test_a_long_name_is_cut_after_a_whole_word():
    assert af.web_name("127.0.0.1", "Acme Customer Relationship Manager") == "acme-customer"
    assert af.web_name("10.0.0.7", "Grafana dashboards") == "grafana-dashboards"  # short names stay as they were
    assert af.web_name("supercalifragilisticexpialidocious-tools.com", "x") == "supercalifragilisticexpi"  # one long word
    assert af.cut_name("event-budget-desk-for-the-whole-team") == "event-budget-desk-for"
    assert len(af.cut_name("a" * 30)) == 24


def test_an_app_added_before_keeps_its_name(tmp_path, monkeypatch):
    import yaml

    from nightskill.config import get_settings

    monkeypatch.setattr(type(get_settings()), "user_apps_file", property(lambda self: tmp_path / "apps.user.yaml"))
    spec = {"kind": "web", "url": "http://127.0.0.1:9000/", "title": "Acme Customer Relationship Manager"}
    old = "acme-customer-relations"  # cut in the middle of a word by an earlier version
    (tmp_path / "apps.user.yaml").write_text(yaml.safe_dump({"apps": {old: spec}}))
    assert af._unique_name(af.web_name("127.0.0.1", spec["title"]), spec) == old
    other = {**spec, "url": "http://127.0.0.1:9001/"}
    assert af._unique_name(af.web_name("127.0.0.1", spec["title"]), other) == "acme-customer"
