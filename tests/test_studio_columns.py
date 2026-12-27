"""Which column of a table goes to which input, as the app suggests it."""

from __future__ import annotations

from nightskill import web_job as W
from nightskill.studio import runs as R


def _match(tmp_path, monkeypatch, head: str, *labels: str) -> dict[str, str]:
    monkeypatch.setenv("NIGHTSKILL_DATA_DIR", str(tmp_path / "data"))
    table = tmp_path / "t.csv"
    table.write_text(head + "\n" + ",".join("x" for _ in head.split(",")) + "\n")
    names = [f"in{n}" for n in range(len(labels))]
    job = W.WebJob(name="t", site="a.test", steps=['await page.goto("http://a.test");'], inputs={n: {"label": text} for n, text in zip(names, labels)}, reads=[], answer="", description="")
    return {job.inputs[n]["label"]: c for n, c in R.look(job, table)["match"].items()}


def test_a_unit_or_a_format_in_brackets_does_not_hide_the_column(tmp_path, monkeypatch) -> None:
    assert _match(tmp_path, monkeypatch, "Date,Amount,Note", "Date (YYYY-MM-DD)", "Amount (USD)", "Note") == {
        "Date (YYYY-MM-DD)": "Date", "Amount (USD)": "Amount", "Note": "Note"}
    assert _match(tmp_path, monkeypatch, "Weight (kg),Name", "Weight", "Name") == {"Weight": "Weight (kg)", "Name": "Name"}


def test_two_that_could_be_meant_are_left_to_the_person(tmp_path, monkeypatch) -> None:
    assert _match(tmp_path, monkeypatch, "Price (EUR),Price (USD)", "Price") == {}
    assert _match(tmp_path, monkeypatch, "Price", "Price (EUR)", "Price (USD)") == {}
    assert _match(tmp_path, monkeypatch, "Price,Price (USD)", "Price", "Price (USD)") == {"Price": "Price", "Price (USD)": "Price (USD)"}
