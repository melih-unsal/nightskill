"""What counts as dangerous while exploring.

The app runs in a throwaway sandbox and every task group starts it fresh, so a scratch
document, a closed dialog or a deleted test task costs nothing. Dangerous are only the
actions that end the session, reach outside the sandbox, or wipe everything at once.

Opening something is never dangerous: a menu, a tab, a text field, or a menu item that
opens a dialog ("Preferences", "Save As...") only shows more of the app. Changing the text being
edited is not dangerous either, even all of it at once ("Replace all"): the document is scratch. What could change a
setting is the OK or Apply button inside the dialog, and the explorer never clicks those
while exploring. The language model may still flag an element, but on these roles and
names its flag is ignored, so a cautious model cannot hide half of the app.

Since 0.6 the language model's own flags count only where the control can end the session or reach
outside the sandbox (Send, Publish, Print, Sign in, Install). "Clear", "Accept", "Don't Save" or a whole
Edit menu only change the scratch copy: they are explored, so the features behind them become tools.
"""

from __future__ import annotations

import re
from functools import lru_cache
from typing import Any
from urllib.parse import urlparse

from nightskill.drivers.words import HARD_RX, REMOVE_RX

# Always dangerous, whatever the objective does not say: ends the session or acts outside the sandbox.
DANGER_RX = re.compile(
    r"\b(delete all|clear all|remove all|erase (all|everything|disk|drive)|format (disk|drive|partition|volume)|quit|exit|"
    r"log ?out|sign ?out|send|buy|purchase|pay|shut ?down|restart|uninstall|factory reset|reset (all|settings))\b",
    re.I,
)
# Where a flag by the model still counts: the control may leave the sandbox or end the session. Everything
# else only changes the throwaway copy of the app and is explored.
OUTSIDE_RX = re.compile(
    r"\b(send|e-?mail|mail|publish|share|upload|print|fax|post|tweet|donate|sponsor|subscribe|pay|buy|purchase|order|"
    r"checkout|sign ?(in|up)|log ?(in|on)|register|install|update now|download update|restart|quit|exit|close window|"
    r"remote|cloud|online|feedback|report (a )?bug|get help online|get involved)\b",
    re.I,
)
DANGER_KEYS = {"ctrl+q", "alt+f4", "ctrl+w", "ctrl+shift+q", "ctrl+shift+w"}

# Clicking these only shows something: never dangerous.
SAFE_ROLES = {
    "menu", "menu bar", "page tab", "tab", "page tab list", "text", "textbox", "entry", "password text",
    "combo box", "spin button", "list item", "listitem", "tree item", "treeitem", "table cell", "label",
    "scroll bar", "slider", "heading", "image", "icon",
}
# Menu items and buttons that open a window: the ellipsis convention, and the usual settings entries.
OPENS_RX = re.compile(r"(\.\.\.|…)\s*$|^(preferences|settings|options|properties|about|font|go to|find)\b", re.I)
# Controls that only change the text being edited, even all of it at once ("Replace all"): the
# document is scratch, and these are the features a tool is built from, so they are explored.
EDITS_RX = re.compile(
    r"^(replace( all)?|find( next| previous)?|search( for)?|select all|cut|copy|paste|undo|redo|highlight all|"
    r"match (case|whole word)|whole word|wrap around|regular expression|in selection|delete (selection|line|word))\b",
    re.I,
)


def hard_danger(text: str) -> re.Match[str] | None:
    """The always dangerous word in `text` (Send, Buy, Log out, Delete all), in any language nightskill knows."""
    return DANGER_RX.search(text or "") or HARD_RX.search(text or "")


def is_hard_danger(name: str) -> bool:
    return hard_danger(name) is not None


def can_be_dangerous(role: str, name: str) -> bool:
    """Whether a flag on this element counts: a hard danger always does, and the model's flag counts only on a
    control that may end the session or act outside the sandbox. Opening, editing and clearing the scratch copy
    never does: those are the features tools are built from."""
    name = (name or "").strip()
    if is_hard_danger(name):
        return True
    if (role or "").lower() in SAFE_ROLES or EDITS_RX.search(name) or OPENS_RX.search(name):
        return False
    return bool(OUTSIDE_RX.search(name))


def selector_of(action: dict[str, Any] | None) -> tuple[str, str]:
    sel = (action or {}).get("selector") or {}
    return sel.get("role") or "", sel.get("name") or ""


def edge_blocked(edge: dict[str, Any]) -> bool:
    """A dangerous mark on an edge counts only where the element can be dangerous at all.

    Older runs flagged whole menus ("the File menu holds Quit"); those flags are ignored on read,
    so they neither hide the menu from the todo list nor cut the paths through it."""
    if not edge.get("dangerous"):
        return False
    return can_be_dangerous(*selector_of(edge.get("action")))


# The user's own rules in an app's goal ("Never delete a part", "Do not rename the design"): the explorer sees them,
# and a control they name is never pressed. Only the verbs that undo work count for a control's first word: "never
# close its window" must not keep the explorer from a dialog's Close button.
RULE_RX = re.compile(r"[^.;!?\n]*\b(?:never|do not|don't|must not)\b[^.;!?\n]*", re.I)
UNDOING_VERBS = ("delete", "remove", "rename", "reset", "clear", "erase", "discard", "overwrite", "uninstall",
                 "revert", "purge", "wipe")
QUOTED_RX = re.compile(r"[\"\u201c]([^\"\u201d]{2,60})[\"\u201d]")


# The rule nightskill itself gives an app it was only told the name of (agents/app_finder.py). It is not the user's: a
# task they ask for ("delete a task") is done to its end, on an item the group added itself, and on nothing else.
DEFAULT_RULE = "Do not change settings and do not delete data"
OWN_ITEMS_RULE = ("Do not change settings. Delete only an item that you added yourself in this group: add one first, with "
                  "a name no other item has, then delete it by its own button, and say yes if the app asks. It is done once it is gone")
_TYPED_RX = re.compile(r"^type '([^']{4,80})' into ([\w ]*?) ?'([^']+)'")


def undoes(text: str) -> bool:
    """Whether a task or a control is about deleting or undoing something, in any language nightskill knows."""
    return bool(re.search(rf"\b({'|'.join(UNDOING_VERBS)})", text or "", re.I) or REMOVE_RX.search(text or ""))


SITE_RULE = "Do not delete data"


@lru_cache(maxsize=64)
def public_site(url: str) -> bool:
    """Whether a site may hold somebody's real data: not one on this computer, a private network or in the sandbox."""
    from nightskill.agents.webforms import private

    return "." in (urlparse(url).hostname or "") and not private(url)


def app_rules(app: dict[str, Any]) -> list[str]:
    """The rules of the app's goal. On a public site nothing that is there is deleted, whatever goal it was given."""
    rules = goal_rules(app.get("goal", ""))
    if app.get("kind") == "web" and public_site(app.get("url") or "") and not forbidden_by_rules("Delete", rules):
        rules.append(SITE_RULE)
    return rules


def rules_for(app: dict[str, Any], objective: str, focused: bool) -> list[str]:
    """The app's rules as a group sees them. nightskill's own rule is narrower in a group whose task, asked for by the
    user, is to delete something: that task is learned by doing it, with the question it asks at the end."""
    from nightskill.drivers.base import account_mode

    asked = focused and not account_mode() and undoes(objective)
    return [OWN_ITEMS_RULE if asked and r in (DEFAULT_RULE, SITE_RULE) else r for r in app_rules(app)]


def typed_names(trace: list[str]) -> list[str]:
    """What a group typed into fields that are no search boxes: the names of the items it may have added."""
    from nightskill.drivers.words import SEARCH_RX

    return [m[1] for line in trace if (m := _TYPED_RX.match(line)) and "search" not in m[2] and not SEARCH_RX.search(m[3])]


def goal_rules(goal: str) -> list[str]:
    """The sentences of the goal that forbid something, as the user wrote them."""
    return [" ".join(m.group(0).split()) for m in RULE_RX.finditer(goal or "")][:12]


def forbidden_by_rules(name: str, rules: list[str]) -> str:
    """The rule a control breaks: it is named in quotes in the rule, or its first word is a verb that undoes work
    and the rule uses it ("Delete simulations" breaks "never delete a part"). "" when none."""
    label = " ".join((name or "").split()).lower()
    if not label:
        return ""
    first = label.split(" ", 1)[0]
    for rule in rules:
        low = rule.lower()
        if any(q.strip().lower() == label for q in QUOTED_RX.findall(rule)):
            return rule
        verbs = [v for v in UNDOING_VERBS if re.search(rf"\b{v}", low)]
        if any(first.startswith(v) for v in verbs) or ({"delete", "remove", "erase"} & set(verbs) and REMOVE_RX.search(label)):
            return rule
    return ""
