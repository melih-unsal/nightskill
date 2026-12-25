"""Prints the controls of every open desktop window, as the accessibility API of Linux (AT-SPI) gives them."""
import sys

import gi

gi.require_version("Atspi", "2.0")
from gi.repository import Atspi  # noqa: E402

SKIP = {"filler", "panel", "separator", "redundant object", "unknown"}


def show(node, depth: int = 0) -> None:
    role, name = node.get_role_name(), node.get_name() or node.get_description() or ""
    states = node.get_state_set()
    if role not in SKIP and states.contains(Atspi.StateType.SHOWING):
        box = node.get_component_iface() and node.get_extents(Atspi.CoordType.SCREEN)
        where = f"  at {box.x},{box.y} size {box.width}x{box.height}" if box else ""
        print(f"{'  ' * depth}{role} {name!r}{where}")
        depth += 1
    for i in range(node.get_child_count()):
        if child := node.get_child_at_index(i):
            show(child, depth)


desktop = Atspi.get_desktop(0)
for i in range(desktop.get_child_count()):
    app = desktop.get_child_at_index(i)
    if app and (len(sys.argv) < 2 or sys.argv[1].lower() in (app.get_name() or "").lower()):
        show(app)
