"""The example file an app opens with while it is learned."""

import asyncio
import os
import time
from pathlib import Path

import pytest

from nightskill import samples
from nightskill.agents import working_file as wf


@pytest.fixture
def kept(tmp_path, monkeypatch) -> Path:
    monkeypatch.setenv("NIGHTSKILL_WORKING_FILES", str(tmp_path / "working"))
    return tmp_path


def test_every_start_gets_a_new_copy_of_the_example_file(kept) -> None:
    home = kept / "home"
    home.mkdir()
    assert samples.fresh_working("notes", home) is None
    (home / "example.ctb").write_text("two notes")
    samples.keep_working("notes", home / "example.ctb")
    first = samples.fresh_working("notes", home)
    assert first == home / "nightskill" / "example.ctb" and not samples.locked("notes")
    first.write_text("what a test did to it")
    (first.parent / "example.ctb~").write_text("a backup")
    again = samples.fresh_working("notes", home)
    assert again.read_text() == "two notes" and [p.name for p in again.parent.iterdir()] == ["example.ctb"]
    samples.keep_working("vault", again, password=True)
    assert samples.locked("vault") and samples.working_file("vault").name == "example.ctb"


def test_outside_a_learning_run_no_app_opens_an_example_file(tmp_path, monkeypatch) -> None:
    monkeypatch.delenv("NIGHTSKILL_WORKING_FILES", raising=False)
    assert samples.fresh_working("notes", tmp_path) is None and samples.working_file("notes") is None


def test_the_saved_file_is_found_where_the_app_put_it(tmp_path) -> None:
    now = time.time()
    (tmp_path / ".config").mkdir()
    (tmp_path / ".config" / "settings").write_text("x")
    assert wf.saved_file(tmp_path, now) is None
    old = tmp_path / "old.txt"
    old.write_text("x")
    os.utime(old, (now - 100, now - 100))
    (tmp_path / "Documents").mkdir()
    (tmp_path / "Documents" / "example.kdbx").write_text("x")
    assert wf.saved_file(tmp_path, now).name == "example.kdbx"
    (tmp_path / samples.WORKING).mkdir()
    (tmp_path / samples.WORKING / "example").write_text("x")
    assert wf.saved_file(tmp_path, now).parent.name == samples.WORKING


def test_only_a_plain_start_gets_an_example_file() -> None:
    assert wf.simple_launch({"launch": "cherrytree --new_window"})
    for launch in ("", "cp /a/b.xhb ~/b.xhb && homebank ~/b.xhb", "app /usr/share/doc/demo.xhb"):
        assert not wf.simple_launch({"launch": launch})


def test_a_scratch_copy_may_delete_what_your_own_app_may_not(kept, monkeypatch) -> None:
    from nightskill import config
    from nightskill.agents.safety import DEFAULT_RULE, app_rules

    goal = f"Learn Notes. {DEFAULT_RULE}."
    monkeypatch.setattr(config, "load_apps_config", lambda: {"notes": {"goal": goal}, "site": {"kind": "web", "goal": goal}})
    assert app_rules(config.get_app("notes")) == [] and any("delete" in r for r in app_rules(config.get_app("site")))
    monkeypatch.delenv("NIGHTSKILL_WORKING_FILES")
    assert app_rules(config.get_app("notes")) == [DEFAULT_RULE]


def test_two_desktops_do_not_take_each_others_files(tmp_path, monkeypatch) -> None:
    from nightskill.generation.pipeline import shares

    names = ["a", "save", "b", "c", "export", "d"]
    assert shares(names, 2, {"save", "export"}) == [["save", "export", "c"], ["a", "b", "d"]]
    assert shares(names, 1, {"save"}) == [["save", "a", "b", "c", "export", "d"]]
    monkeypatch.setattr(samples, "samples_dir", lambda: tmp_path)
    (tmp_path / "result.png").write_text("an export")
    monkeypatch.setenv("NIGHTSKILL_SECOND_DESKTOP", "1")
    samples.ensure()
    assert (tmp_path / "result.png").exists() and (tmp_path / samples.NOTES).exists()
    monkeypatch.delenv("NIGHTSKILL_SECOND_DESKTOP")
    samples.ensure()
    assert not (tmp_path / "result.png").exists()


def test_the_lesson_gets_what_the_web_said_about_creating_and_saving() -> None:
    from nightskill.agents.research import Target

    said = wf.how_lines([Target(name="create a node", how="Tree > Add Node"), Target(name="print the tree", how="File > Print"),
                         Target(name="save a document", how="")])
    assert said == "- create a node: Tree > Add Node"


def test_open_and_import_have_a_real_file_to_work_on(kept, monkeypatch) -> None:
    monkeypatch.setattr(samples, "samples_dir", lambda: kept / "samples")
    (kept / "example.kdbx").write_text("a vault")
    assert "file of this app" not in samples.describe("vault")
    samples.keep_working("vault", kept / "example.kdbx", password=True)
    samples.ensure("vault")
    assert (kept / "samples" / "example.kdbx").read_text() == "a vault"
    assert "example.kdbx: a file of this app" in samples.describe("vault") and samples.PASSWORD in samples.describe("vault")
    samples.ensure("other")
    assert not (kept / "samples" / "example.kdbx").exists() and "file of this app" not in samples.describe("other")


def test_the_example_is_saved_with_the_ending_of_the_app() -> None:
    assert [wf.file_name(e) for e in (".KDBX", "", "a file", "../x")] == ["example.kdbx", "example", "example", "example"]
    assert "in no group" in wf.task_text("password database", "", Path("/x/example.kdbx"))


def test_the_explorers_hear_when_the_example_is_not_in_view() -> None:
    seen, away = (wf.note(wf.Working(name="a.kdbx", holds=["Example one"], in_view=v)) for v in (True, False))
    assert "not on the first screen" in away and "not on the first screen" not in seen


def test_what_is_there_is_saved_when_the_actions_are_used_up(tmp_path, monkeypatch) -> None:
    from nightskill.drivers.base import Element, Snapshot

    path, did = tmp_path / samples.WORKING / "example.gsb", []
    path.parent.mkdir()

    async def no_wait(_s: float) -> None:
        return None
    monkeypatch.setattr(wf.asyncio, "sleep", no_wait)

    class Driver:
        asks = False

        async def snapshot(self) -> Snapshot:
            field = [Element(id="e1", role="text", name="Name:", window="Save as")]
            return Snapshot(app="a", driver="d", window_title="Save as", windows=["a", "Save as"], elements=field) if "ctrl+s" in did else Snapshot(app="a", driver="d", window_title="a", windows=["a"])

        async def act(self, action) -> None:  # noqa: ANN001
            did.append(action.keys or action.text)
            if action.keys == ("Return" if self.asks else "ctrl+s"):
                path.write_text("x")
    asyncio.run(wf.save_as_it_is(Driver(), path, tmp_path, 0))
    assert path.exists() and did == ["Escape", "ctrl+s"]
    path.unlink()
    did.clear()
    Driver.asks = True  # never saved before: the app asks for the name
    asyncio.run(wf.save_as_it_is(Driver(), path, tmp_path, 0))
    assert path.exists() and did == ["Escape", "ctrl+s", str(path), "Return"]


def test_the_question_whether_to_save_is_answered_yes(tmp_path, monkeypatch) -> None:
    from nightskill.drivers.base import Element, Snapshot

    path, did = tmp_path / samples.WORKING / "example.gsb", []
    path.parent.mkdir()

    async def no_wait(_s: float) -> None:
        return None
    monkeypatch.setattr(wf.asyncio, "sleep", no_wait)

    class Driver:
        async def snapshot(self) -> Snapshot:
            asks = "ctrl+s" in did
            buttons = [Element(id=f"e{n}", role="push button", name=b, window="Warning") for n, b in enumerate(("No", "Save"))]
            return Snapshot(app="a", driver="d", window_title="Warning" if asks else "a", windows=["a", "Warning"][:1 + asks], elements=buttons if asks else [])

        async def act(self, action) -> None:  # noqa: ANN001
            did.append(action.keys or action.element_id)
            if action.element_id == "e1":
                path.write_text("x")
    asyncio.run(wf.save_as_it_is(Driver(), path, tmp_path, 0))
    assert path.exists() and did == ["Escape", "ctrl+s", "e1"]


def test_a_file_shows_by_the_window_it_opens() -> None:
    assert wf.other_window(["Grisbi Application"], ["My accounts - Grisbi"])
    assert not wf.other_window(["Grisbi Application"], ["Grisbi Application", "Error"])
    assert not wf.other_window(["Untitled 1 - Writer"], ["Untitled 2 - Writer"])
    assert not wf.other_window([], ["Writer"])


def test_the_sample_sound_is_a_real_one_with_tags(tmp_path) -> None:
    import io
    import wave

    data = samples.sound()
    with wave.open(io.BytesIO(data)) as w:
        assert (w.getnchannels(), w.getframerate(), w.getnframes()) == (1, 22050, 22050)
    assert b"INAM" in data and b"Example tone" in data and int.from_bytes(data[4:8], "little") == len(data) - 8
