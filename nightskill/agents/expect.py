"""Whether an action did what the explorer said it would, checked without a model call.

Every plan item may carry `expect`: what the screen should show after the action ("dialog 'Preferences' opens",
"the display shows 5"). In a real OpenRocket run the explorer clicked "Nose Cone" then "Edit" 20 times, each time sure
the next try would open the dialog: nothing told it that the last try had not. Here the expectation is compared with
what the action did (the new window title, the controls that appeared, the texts that changed), by words, and the
explorer is told when it clearly was not met.

The check is cautious on purpose: a wrong "not as expected" throws away a good plan and costs a model call, so it
says False only when nothing changed at all, or when the expectation names something (in quotes) that nothing on the
new screen shows. When the words cannot tell (a state change, a vague expectation), it says None and nothing happens.
"""

from __future__ import annotations

import os
import re
from typing import Any

# Words that say what kind of thing shows, not which one: every screen has a window, a button, a value.
STOP = {
    "a", "an", "the", "and", "or", "of", "to", "in", "into", "on", "at", "for", "with", "from", "by", "as", "is", "are",
    "be", "been", "being", "should", "will", "would", "can", "could", "may", "might", "must", "it", "its", "this",
    "that", "these", "those", "then", "now", "there", "here", "new", "some", "all", "any", "more", "one", "each",
    "other", "same", "up", "out", "after", "before", "where", "which", "who", "what", "when", "so", "has", "have",
    "open", "opens", "opened", "opening", "appear", "appears", "appeared", "show", "shows", "shown", "showing",
    "display", "displays", "displayed", "visible", "see", "seen", "get", "gets", "become", "becomes", "change",
    "changes", "changed", "update", "updates", "updated", "close", "closes", "closed", "go", "goes", "back", "move",
    "moves", "list", "lists", "listed", "contain", "contains", "containing", "let", "lets", "allow", "allows", "set",
    "screen", "window", "dialog", "popup", "menu", "submenu", "item", "items", "entry", "entries", "button", "buttons",
    "push", "tab", "tabs", "page", "pages", "field", "fields", "box", "check", "radio", "combo", "label", "labels",
    "text", "value", "values", "control", "controls", "panel", "pane", "area", "content", "contents", "option",
    "options", "row", "rows", "cell", "cells", "table", "tree", "link", "toolbar", "view", "form", "editor", "result",
    "results", "current", "selected", "their", "his", "her", "app", "application", "main",
}
# A state change (a ticked box, a selected row) is not in the titles, controls or texts compared here.
STATE_RX = re.compile(r"\b(checked|unchecked|ticked|unticked|selected|deselected|enabled|disabled|expanded|"
                      r"collapsed|toggled|focused|focus|pressed|highlighted|active|inactive|sensitive)\b", re.I)
# "Nothing happens" is an expectation too, and a screen that stays the same meets it.
NOTHING_RX = re.compile(r"\b(nothing|no (visible )?change|unchanged|stays?|remains?|still)\b", re.I)
# Names in quotes ('Preferences', "Nose cone"); an apostrophe inside a word (Don't) is not a quote.
QUOTED_RX = re.compile(r"(?<![A-Za-z0-9])'([^']+)'(?![A-Za-z0-9])|\"([^\"]+)\"")
WORD_RX = re.compile(r"[a-z0-9]+")


def words(text: str) -> set[str]:
    """The words of a text that can tell one screen from another: lower case, without the generic ones."""
    return {w for w in WORD_RX.findall((text or "").lower()) if w not in STOP and (len(w) > 1 or w.isdigit())}


def _same(a: str, b: str) -> bool:
    # "edit" and "editing", "configure" and "configuration": one word in another form. A wrong match only costs the
    # verdict (None and True both let the plan go on), so the rule may be loose.
    if a == b:
        return True
    short, long_ = sorted((a, b), key=len)
    if len(short) >= 4 and long_.startswith(short):
        return True
    common = len(os.path.commonprefix([a, b]))
    return common >= 6 and common >= len(short) - 2


def expectation_met(expect: str, evidence: list[str], changed: bool, own: str = "") -> bool | None:
    """True when the evidence shows what `expect` says, False when it clearly does not, None when the words cannot
    tell. `evidence` is what the action brought (the new window title, the controls that appeared, the changed texts);
    `changed` says whether anything changed at all; `own` is the name of the control acted on, which is no evidence
    (it was there before the click)."""
    expect = (expect or "").strip()
    if not expect or NOTHING_RX.search(expect) or STATE_RX.search(expect):
        return None  # a ticked box or a selected row changes no title, control or text: not seen here
    if not changed:
        return False  # it said something would show, and nothing did
    mine = words(own)
    want = words(expect) - mine
    if not want:
        return None
    have: set[str] = set()
    for e in evidence:
        have |= words(e)
    if any(_same(w, h) for w in want for h in have):
        return True
    named = set()
    for m in QUOTED_RX.finditer(expect):
        named |= words(m.group(1) or m.group(2) or "")
    # Only a name in quotes is specific enough to say no: plain words ("the list grows") may describe what shows in
    # other words than the screen's.
    return False if named - mine else None


def check(expect: str, *, window: str, moved: bool, effect: dict[str, Any], before: list[str], after: list[str],
          note: str = "", own: str = "") -> bool | None:
    """The expectation of the last action against what observe saw: the window title (when the screen changed),
    the controls that appeared, the texts that changed and the driver's note on the action ("the canvas changed")."""
    old, new = set(before), set(after)
    shown = [c for c in after if c not in old]
    hidden = [c for c in before if c not in new]
    changes = [str(v.get("to") or "") for v in (effect.get("changed") or {}).values()]
    evidence = [*([window] if moved else []), *shown, *changes, *([note] if note else [])]
    changed = moved or bool(shown or hidden or changes or note)
    return expectation_met(expect, evidence, changed, own)


def mark(expect: str) -> str:
    """The words added to a recent step whose expectation was not met."""
    return f" -> NOT AS EXPECTED (expected: {' '.join(expect.split())[:120]})"
