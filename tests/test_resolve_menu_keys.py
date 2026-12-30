"""A menu item is the same one with the keys of its shortcut in its name and without them."""

from __future__ import annotations

import pytest

from nightskill.drivers.base import Element, resolve_selector


def _items(*names: str, role: str = "menu item") -> list[Element]:
    return [Element(id=str(i), role=role, name=n, path=str(i)) for i, n in enumerate(names)]


@pytest.mark.parametrize("asked,shown", [
    ("Debug log", "Debug log Ctrl+Shift+D"), ("Debug log Ctrl+Shift+D", "Debug log"), ("Save as...", "Save as... Ctrl+Shift+S"),
    ("Rename", "Rename F2"), ("Close", "Close Alt-F4")])
def test_the_keys_do_not_matter(asked: str, shown: str) -> None:
    items = _items("Open Ctrl+O", shown, "License")
    assert resolve_selector(items, {"role": "menu item", "name": asked}).name == shown
    radio = _items(shown, role="radio menu item")
    assert resolve_selector(radio, {"role": "radio menu item", "name": asked}).name == shown


def test_two_items_that_differ_only_in_their_keys_are_not_guessed_between() -> None:
    assert resolve_selector(_items("Paste Ctrl+V", "Paste Ctrl+Shift+V"), {"role": "menu item", "name": "Paste"}) is None


def test_other_controls_keep_their_names() -> None:
    assert resolve_selector(_items("Rename F2", role="push button"), {"role": "push button", "name": "Rename"}) is None
