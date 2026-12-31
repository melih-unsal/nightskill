"""A tool may give the row it was called with another name: the repeat test then calls it with the new one."""

from __future__ import annotations

import pytest

from nightskill.runtime import ns_runtime as rt

ARGS = {"motor": "B6", "configuration": "[B4-4]"}


def test_the_new_name_of_the_row_is_the_next_argument() -> None:
    told = "Search: D12 -> B6; new row '[B6-4]'; row '[B4-4]' is gone; the document has unsaved changes now"
    assert rt.renamed({"result": "x", "explanation": told}, ARGS) == {"motor": "B6", "configuration": "[B6-4]"}
    assert ARGS["configuration"] == "[B4-4]"


@pytest.mark.parametrize("told", [
    "row '[B4-4]' is gone",  # deleted, not renamed
    "new row '[B6-4]'",
    "new row '[B6-4]'; row '[A8-3]' is gone",  # another row than the one it was called with
    "new row 'a'; new row 'b'; row '[B4-4]' is gone",  # which one is it now?
    "",
])
def test_nothing_else_is_a_new_name(told: str) -> None:
    assert rt.renamed({"explanation": told}, ARGS) is None


def test_an_answer_without_an_explanation_has_no_new_name() -> None:
    assert rt.renamed("text", ARGS) is None and rt.renamed(None, ARGS) is None and rt.renamed({}, ARGS) is None


def test_a_row_of_another_page_is_told_when_its_name_changes(monkeypatch: pytest.MonkeyPatch) -> None:
    """The call begins on the page of the parts; the table of the configurations is on the next one."""
    page = {"tables": [], "windows": ["rocket"], "elements": [], "texts": []}

    def table(first: str) -> dict:
        return {**page, "tables": [{"columns": ["Configuration", "Inner Tube"],
                                    "rows": [[f"[{first}]", f"{first} Automatic"], ["[C6-3]", "C6-3 Automatic"]]}]}

    monkeypatch.setattr(rt, "_tables_seen", {})
    monkeypatch.setattr(rt, "_changes", [])
    monkeypatch.setattr(rt, "_look", lambda: table("B4-4"))
    monkeypatch.setattr(rt, "_act", lambda *a, **k: {"ok": True})
    monkeypatch.setattr(rt, "_selector", lambda step, params: {"role": "table row", "name": "[B4-4], Inner Tube"})
    rt._run_steps([{"op": "click", "role": "table row", "name": "{configuration}, Inner Tube"}], ARGS)
    told = rt.explain(page, table("B6-4"))
    assert "new row '[B6-4]'" in told and "row '[B4-4]' is gone" in told
    assert rt.renamed({"explanation": told}, ARGS) == {"motor": "B6", "configuration": "[B6-4]"}


def test_a_row_called_with_more_of_its_cells_is_found_again() -> None:
    told = "Name: Simulation 2 -> Windy; new row 'Windy'; row 'Simulation 2' is gone"
    args = {"simulation": "Simulation 2 [B4-4]", "name": "Windy"}
    assert rt.renamed({"explanation": told}, args) == {"simulation": "Windy [B4-4]", "name": "Windy"}
    assert rt.renamed({"explanation": told}, {"simulation": "Simulation 21", "name": "Windy"}) is None
