"""One call that tries a setting at several values, reads what came of each and leaves the best one (ns_runtime.try_values)."""

from __future__ import annotations

import json

import pytest

from nightskill.generation import render
from nightskill.generation.specs import Param, Step, ToolSpec
from nightskill.runtime import ns_runtime as rt

SPECS = {
    "shop_set_price": {"name": "shop_set_price", "params": [{"name": "price", "type": "number"}, {"name": "note", "type": "string", "optional": True}],
                       "read_only": False, "destructive": False},
    "shop_read_profit": {"name": "shop_read_profit", "params": [], "read_only": True, "destructive": False},
    "shop_delete_all": {"name": "shop_delete_all", "params": [], "read_only": False, "destructive": True},
}


@pytest.fixture
def shop(monkeypatch):
    """A shop whose profit is highest at a price of 30, and which refuses prices over 90."""
    state = {"price": 10.0, "calls": [], "clock": 0.0, "takes": 1.0}

    def run(_app, spec, params, keep=True):
        state["clock"] += state["takes"]
        if spec["name"] == "shop_read_profit":
            if state.pop("late", None):
                return json.dumps([{"name": "Total", "profit_month": ""}])
            return json.dumps([{"name": "Total", "profit_month": f"{1000 - (state['price'] - 30) ** 2:,.0f} EUR"}])
        state["calls"].append(params["price"])
        if params["price"] > 90:
            raise rt.ToolError("the price is too high")
        state["price"] = state["price"] if state.get("stuck") else params["price"]
        return "saved"

    monkeypatch.setattr(rt, "run_tool", run)
    monkeypatch.setattr(rt.time, "monotonic", lambda: state["clock"])
    return state


def tried(prices, **more):
    return rt.try_values({"name": "shop"}, SPECS, "shop_set_price", [{"price": p} for p in prices], "shop_read_profit",
                         more.pop("column", "Profit month"), **more)


def test_the_best_value_stays_set(shop):
    out = tried([20, 30, 40])
    assert json.loads(out["result"]) == [{"price": 20, "Profit month": "900 EUR"}, {"price": 30, "Profit month": "1,000 EUR"},
                                         {"price": 40, "Profit month": "900 EUR"}]
    assert shop["price"] == 30 and shop["calls"] == [20, 30, 40, 30]
    assert "Before: Profit month 600 EUR." in out["explanation"] and '{"price": 30}, the highest: Profit month 1,000 EUR' in out["explanation"]


def test_a_result_that_is_not_there_yet_is_read_again(shop):
    shop["late"] = True
    assert "Before: Profit month 600 EUR." in tried([20])["explanation"]


def test_the_lowest_or_the_last_can_stay_set(shop):
    tried([20, 60, 30], keep="lowest")
    assert shop["price"] == 60
    tried([20, 60, 30], keep="last")
    assert shop["price"] == 30


def test_it_says_when_nothing_was_better(shop):
    shop["price"] = 30
    assert "None of them is better than before" in tried([50, 60])["explanation"]


def test_a_try_that_fails_is_a_row_and_two_in_a_row_end_it(shop):
    out = tried([20, 95, 40, 96, 97, 30])
    rows = json.loads(out["result"])
    assert rows[1]["Profit month"].startswith("error: the price is too high") and len(rows) == 5
    assert 'Not tried yet: [{"price": 30}]' in out["explanation"] and shop["price"] == 20


def test_it_ends_before_the_client_gives_up_and_says_what_is_left(shop):
    shop["takes"] = 5.0
    out = tried([20, 25, 30, 35, 40, 45, 50])
    assert shop["clock"] <= 60 and "Not tried yet: " in out["explanation"] and shop["price"] == 30


@pytest.mark.parametrize("call, why", [
    (dict(tool="shop_nothing"), "none"), (dict(tool="shop_delete_all"), "on its own"), (dict(read="shop_delete_all"), "on its own"),
    (dict(tries=[]), "empty"), (dict(tries=[{"cost": 1}]), "no input 'cost'"), (dict(tries=[{"note": "x"}]), "also needs price"),
    (dict(keep="best"), "highest, lowest or last")])
def test_a_wrong_call_does_nothing(shop, call, why):
    args = dict(tool="shop_set_price", tries=[{"price": 1}], read="shop_read_profit", column="profit_month", keep="highest") | call
    with pytest.raises(rt.ToolError, match=why):
        rt.try_values({"name": "shop"}, SPECS, **args)
    assert shop["calls"] == []


def test_a_column_that_is_not_there_changes_nothing(shop):
    with pytest.raises(rt.ToolError, match="does not say 'Cost'"):
        tried([20], column="Cost")
    assert shop["calls"] == []


def test_only_a_server_with_something_to_try_gets_the_tool():
    sets = ToolSpec(name="shop_set_price", description="d", params=[Param(name="price", type="number", description="p")],
                    steps=[Step(op="type", role="text", name="Price", text="{price}")], returns="r", read_only=False, destructive=False)
    says = ToolSpec(name="shop_read", description="d", params=[], steps=[Step(op="read", source="rows")], returns="r", read_only=True)
    app = {"name": "my-shop", "kind": "desktop"}
    assert render.try_tool(app, [sets, says]) == "my_shop_try_values"
    assert render.try_tool(app, [says]) == render.try_tool(app, [sets]) == ""
    assert render.try_tool(app | {"kind": "web"}, [sets, says]) == ""


def test_a_message_on_the_picture_is_told_with_the_try_it_belongs_to(shop, monkeypatch):
    real = rt.run_tool

    def drawn(app, spec, params, keep=True):
        out = real(app, spec, params, keep)
        rt._drawn_now.clear()
        if spec["name"] == "shop_set_price":
            rt._drawn_now[:] = ["Price list", *(["The price is too high"] if shop["price"] > 25 else [])]
        return out
    monkeypatch.setattr(rt, "run_tool", drawn)
    rows = json.loads(tried([20, 30])["result"])
    assert "drawn_on_screen" not in rows[0] and rows[1]["drawn_on_screen"] == "The price is too high"


def test_tries_that_all_give_the_same_say_so(shop, monkeypatch):
    shop["stuck"] = True
    assert "All of them gave the same" in tried([20, 30])["explanation"]
