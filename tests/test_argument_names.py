"""An argument named after a word of Python ("from" and "to" of a report) must not break the generated server: one such
name made it a syntax error, and all 44 tools a HomeBank run had built failed their tests together."""

import ast

from nightskill.generation.render import render_server
from nightskill.generation.specs import ToolSpec, validate_spec


def report() -> ToolSpec:
    return ToolSpec(**{
        "name": "bank_balance_report", "description": "Shows the balance report between two dates.", "evidence": [1],
        "params": [{"name": n, "type": "string", "description": n} for n in ("from", "to")],
        "steps": [{"op": "type", "role": "text", "name": "From", "text": "{from}"},
                  {"op": "type", "role": "text", "name": "To", "text": "{to}"}, {"op": "read", "source": "window"}],
        "returns": "the window title",
        "tests": [{"args": [{"name": "from", "value": "01/01/2023"}, {"name": "to", "value": "02/01/2023"}],
                   "setup": [{"tool": "bank_filter", "args": [{"name": "from", "value": "x"}]}], "expect_contains": "Balance"}]})


def test_a_python_word_as_argument_is_renamed_everywhere_and_the_server_is_valid(tmp_path):
    spec = report()
    assert validate_spec(spec, {1}) is None
    assert [p.name for p in spec.params] == ["from_", "to"] and spec.steps[0].text == "{from_}"
    assert spec.tests[0].args[0].name == "from_" and spec.tests[0].setup[0].args[0].name == "from_"
    spec.tests[0].setup = []  # the tool it calls is not in this server
    folder = render_server({"name": "bank", "title": "Bank", "kind": "desktop"}, [spec], "r1", root=tmp_path)
    ast.parse((folder / "server.py").read_text())
    validate_spec(spec, {1})
    assert spec.params[0].name == "from_"  # a second look changes nothing


def test_two_arguments_of_one_name_are_told_to_the_model():
    spec = report()
    spec.params[1].name = "from"
    assert "same name" in (validate_spec(spec, {1}) or "")
