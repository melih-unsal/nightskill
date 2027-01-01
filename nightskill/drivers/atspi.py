"""LinuxAtspiDriver: AT-SPI2 accessibility tree + xdotool input + mss screenshots.

Runs inside the sandbox desktop (one daemon process per display), where the
AT-SPI bus of that display is reachable. AT-SPI calls are blocking D-Bus calls,
so they all run on one dedicated thread.
"""

from __future__ import annotations

import asyncio
import contextlib
import hashlib
import html
import io
import logging
import os
import re
import shlex
import shutil
import subprocess
import tempfile
import time
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from nightskill.drivers.base import (
    clean_up,
    own_home,
    ACTIONABLE_ROLES,
    TEXT_ROLES,
    Action,
    account_refusal,
    ActionResult,
    Element,
    Snapshot,
    UIDriver,
    DRAW_MODES,
    SILENT,
    CUT_NAME,
    drag_points,
    draw_strokes,
    name_apart,
    resolve_selector,
)
from nightskill.drivers import drawn_labels, drawn_rows, in_the_way, position_check
from nightskill.drivers.still import IDLE_S, REST_S, Still
from nightskill.drivers.xdo import Xdotool

log = logging.getLogger(__name__)  # not nightskill.log: the sandbox image ships drivers/ and sandbox/ only

MAX_NODES = 3000
MAX_DEPTH = 40
CLICK_ACTION_NAMES = ("click", "press", "activate", "jump", "toggle", "open")
OTHER_NAME_S = 3.0  # how long only a window with another name is there, before it is taken for the app
STARTUP_QUESTION_S = 1.5  # how long a question the app asks as it opens (Image Recovery) may take to show


def _run(cmd: str | list[str], timeout: float = 10.0, check: bool = False) -> subprocess.CompletedProcess:
    args = shlex.split(cmd) if isinstance(cmd, str) else cmd
    return subprocess.run(args, capture_output=True, text=True, timeout=timeout, check=check)


_xdotool = Xdotool()


def xdotool(*args: str) -> str:
    out = _xdotool.run(args)
    return _run(["xdotool", *args]).stdout.strip() if out is None else out


def click_mouse(double: bool = False) -> None:
    """A click where the mouse is. xdotool pauses after each click, 0.1 s when it is not told otherwise."""
    xdotool("click", *(["--repeat", "2", "--delay", "60"] if double else ["--delay", "0"]), "1")


def take_screenshot_png() -> bytes:
    import mss
    from PIL import Image

    with mss.mss() as sct:
        mon = sct.monitors[0]
        raw = sct.grab(mon)
        img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        return buf.getvalue()


def grab_box(box: tuple[int, int, int, int]) -> Any:
    """A part of the screen as a PIL image (the canvas, to see what a stroke changed)."""
    import mss
    from PIL import Image

    x, y, w, h = box
    with mss.mss() as sct:
        raw = sct.grab({"left": x, "top": y, "width": w, "height": h})
        return Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")


def changed_share(before: Any, after: Any) -> float:
    """The share of pixels that changed between two grabs of the same box (0 to 1)."""
    from PIL import ImageChops

    diff = ImageChops.difference(before, after).convert("L").point(lambda v: 255 if v > 12 else 0)
    hist = diff.histogram()
    return hist[255] / max(1, sum(hist))


def color_words(r: int, g: int, b: int) -> str:
    """A color as a person names it: "dark blue", "light yellow", "gray"."""
    import colorsys

    h, sat, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
    if v < 0.12:
        return "black"
    if sat < 0.15:
        return "white" if v > 0.9 else "light gray" if v > 0.65 else "gray" if v > 0.35 else "dark gray"
    hue = next(name for top, name in ((15, "red"), (45, "orange"), (70, "yellow"), (160, "green"), (200, "cyan"),
                                      (260, "blue"), (300, "purple"), (345, "pink"), (360, "red")) if h * 360 < top)
    return f"dark {hue}" if v < 0.4 else f"light {hue}" if v > 0.85 and sat < 0.5 else hue


def _main_colors(img: Any, most: int = 3) -> str:
    """The colors that cover most of a part of the canvas, by name, with the most common shade of each and its
    share: "blue #243c84 90%, yellow #fcd03c 6%". A soft brush's edges count with the color they belong to."""
    from PIL import Image

    small = img.resize((64, 64), Image.NEAREST)  # samples, not averages: a thin yellow stroke stays yellow
    names: dict[str, dict[tuple[int, int, int], int]] = {}
    for px in small.getdata():
        shade = (min(255, px[0] // 24 * 24 + 12), min(255, px[1] // 24 * 24 + 12), min(255, px[2] // 24 * 24 + 12))
        by = names.setdefault(color_words(*shade), {})
        by[shade] = by.get(shade, 0) + 1
    total = 64 * 64
    parts = []
    for name, shades in sorted(names.items(), key=lambda kv: -sum(kv[1].values()))[:most]:
        n = sum(shades.values())
        if n / total >= 0.02 or not parts:
            r, g, b = max(shades, key=shades.get)
            parts.append(f"{name} #{r:02x}{g:02x}{b:02x} {round(100 * n / total)}%")
    return ", ".join(parts)


def canvas_words(before: Any, after: Any, box: tuple[int, int, int, int], to_screen: Any) -> str:
    """What the canvas looks like now, in words an agent that cannot see it can use: where the change is and the
    main colors of each ninth of the canvas, both in the image's own pixels."""
    from PIL import ImageChops

    x, y, w, h = box
    s0, s1 = to_screen((0.0, 0.0)), to_screen((1000.0, 1000.0))
    kx, ky = 1000 / ((s1[0] - s0[0]) or 1), 1000 / ((s1[1] - s0[1]) or 1)

    def image_point(sx: float, sy: float) -> tuple[int, int]:
        return max(0, round((sx - s0[0]) * kx)), max(0, round((sy - s0[1]) * ky))

    out = []
    from PIL import ImageFilter

    mask = ImageChops.difference(before, after).convert("L").point(lambda v: 255 if v > 12 else 0)
    # Thin lines that come and go on their own (the dashed edge of the image, a selection's outline) are not the
    # change: they are worn away first, unless nothing thicker changed.
    worn = mask.filter(ImageFilter.MinFilter(5)).getbbox()
    changed = (max(0, worn[0] - 2), max(0, worn[1] - 2), min(w, worn[2] + 2), min(h, worn[3] + 2)) if worn \
        else mask.getbbox()
    if changed:
        a, b = image_point(x + changed[0], y + changed[1]), image_point(x + changed[2], y + changed[3])
        out.append(f", from {a[0]},{a[1]} to {b[0]},{b[1]} (image pixels)")
    # The image's own area: from where its first pixel shows (the pane may hold rulers and padding around it).
    ox, oy = min(max(0, round(s0[0] - x)), w - 3), min(max(0, round(s0[1] - y)), h - 3)
    iw, ih = w - ox, h - oy
    cells = []
    for row, rname in enumerate(("top", "middle", "bottom")):
        for col, cname in enumerate(("left", "middle", "right")):
            cx0, cy0 = ox + col * iw // 3, oy + row * ih // 3
            part = after.crop((cx0, cy0, cx0 + iw // 3, cy0 + ih // 3))
            a, b = image_point(x + cx0, y + cy0), image_point(x + cx0 + iw // 3, y + cy0 + ih // 3)
            where = "center" if (rname, cname) == ("middle", "middle") else f"{rname} {cname}"
            cells.append(f"{where} ({a[0]},{a[1]} to {b[0]},{b[1]}): {_main_colors(part)}")
    out.append(". The canvas now looks like this: " + "; ".join(cells))
    return "".join(out)


MAX_SHOWN_CELLS = 300
BUSY_LOOKS = 20  # looks at an app that is open and shows no window, half a second apart


MAX_TABLES = 6
GRID_ROWS, GRID_COLS = 100, 40  # a bigger table is a sheet: its cells stay single elements (see _shown_cells)
LIST_COLS = 20  # a long table with named columns and at most this many is a list: its rows in view are read
SEARCHED_ROWS = 5000  # rows of a long list that are looked through for one that is not in view
CELLS_OFFERED = 60  # cells offered as controls in a table where a click chooses a cell, not a row


def _cell_text(cell: Any) -> str:
    try:
        name = (cell.name or "").strip()
    except Exception:  # noqa: BLE001
        name = ""
    if name:
        return name
    try:
        if text := cell.queryText().getText(0, -1).strip():
            return text
    except Exception:  # noqa: BLE001 - an icon, a check box: no text
        pass
    try:  # GTK: a column that shows an icon next to its text is a cell with a cell for each
        inner = [(cell.getChildAtIndex(i).name or "").strip() for i in range(min(cell.childCount, 6))]
    except Exception:  # noqa: BLE001
        return ""
    return " ".join(n for n in inner if n)


TABLE_ROLES = ("table", "tree table")


def _table_grid_at(table: Any) -> dict[str, Any] | None:
    """_table_grid with "_at": the table's index of each row it kept (its empty rows are left out)."""
    try:
        t = table.queryTable()
        nrows, ncols = t.nRows, t.nColumns
    except Exception:  # noqa: BLE001
        return None
    if nrows < 0 or not 0 < ncols <= GRID_COLS or (nrows > GRID_ROWS and ncols > LIST_COLS):
        return None
    cols = []
    for c in range(ncols):
        try:
            head = t.getColumnHeader(c)
            cols.append(((head.name if head is not None else "") or t.getColumnDescription(c) or "").strip())
        except Exception:  # noqa: BLE001
            cols.append("")
    if nrows > GRID_ROWS and not any(c and not re.fullmatch(r"[A-Z]{1,2}|\d+", c) for c in cols):
        return None  # a sheet: its columns are A, B, C or have no names
    rows, at = [], []
    shown = range(nrows) if nrows <= GRID_ROWS else _rows_in_view(table, nrows, ncols)
    for r in shown:
        row = []
        for c in range(ncols):
            try:
                row.append(_cell_text(t.getAccessibleAt(r, c)))
            except Exception:  # noqa: BLE001
                row.append("")
        if any(row):
            rows.append(row)
            at.append(r)
    # A list that opened with nothing in it is told too, by its headers: else the one behind it is taken for it.
    grid = {"columns": cols, "rows": rows, "_at": at} if rows or (nrows == 0 and any(cols)) else None
    if grid and nrows > GRID_ROWS:
        grid["first"], grid["of"] = shown[0] + 1, nrows
    return grid


def _rows_in_view(table: Any, nrows: int, ncols: int) -> range:
    """The rows of a long list that are on the screen: the cells at the top and at the bottom of its view tell which.
    The first ones where the toolkit does not say."""
    import pyatspi

    try:
        x, y, _, h = _view(table)
        at = [table.queryComponent().getAccessibleAtPoint(x + 5, yy, pyatspi.DESKTOP_COORDS) for yy in (y + 5, y + h - 5)]
        top, last = (c.getIndexInParent() // ncols if c is not None else -1 for c in at)
    except Exception:  # noqa: BLE001
        return range(GRID_ROWS)
    if not 0 <= top < nrows:
        return range(GRID_ROWS)
    return range(top, min(nrows, top + GRID_ROWS, last + 1 if last >= top else nrows))


def _table_grid(table: Any) -> dict[str, Any] | None:
    """A table that tells its rows and columns, as {"columns": [header, ...], "rows": [[cell, ...], ...]}: the
    same shape as a web page's tables, so a read gets whole rows. None for a sheet (too big), an empty table
    without headers or one that does not tell its cells."""
    grid = _table_grid_at(table)
    if grid:
        grid.pop("_at")
    return grid


VIEW_HOPS = 10  # ancestors of a table that are asked whether they scroll
ROW_ELEMENTS = 30  # rows of a table offered as controls, from the top
ROW_NAME_CELLS = 2  # a row is named by its first cells that hold a value ("Estes D12", "Simulation 4 [C6-5]")


NOWHERE = -(2**30)  # GTK places what it does not draw (a hidden column) at the smallest number there is


def _ticked(el: Element, acc: Any) -> str:
    """What a menu item with a mark says once it was clicked: its menu closes with the click, so the next screen does not
    show that "Attack" is the playing style now. Empty for everything else, and for a check mark that did not change: an
    app that builds its menu anew each time (Typora) still answers for the old one, with the mark it had before."""
    if el.role not in ("radio menu item", "check menu item"):
        return ""
    import pyatspi

    try:
        time.sleep(0.1)
        state = acc.getState()
        if state.contains(pyatspi.STATE_DEFUNCT) or not state.getStates():
            return ""  # the item went with its menu: it has no mark any more, whatever the app keeps
        on = state.contains(pyatspi.STATE_CHECKED)
    except Exception:  # noqa: BLE001 - its menu is gone
        return ""
    if el.role == "radio menu item":
        return "it is the one chosen in its menu now, so the app took it" if on else ""
    if on == ("checked" in el.states):
        return ""
    return "it is ticked now" if on else "it is not ticked now"


def _view(table: Any) -> tuple[int, int, int, int] | tuple[()]:
    """The part of the screen a table can show in (x, y, width, height), () when nothing it is in scrolls. The table is
    not always right inside what scrolls: it can be on a tab of a tab list that is wider than its half of the window."""
    import pyatspi

    boxes, up = [], table.parent
    for _ in range(VIEW_HOPS):
        if up is None or up.getRoleName() in ("frame", "dialog", "window", "application"):
            break
        if up.getRoleName() in ("viewport", "scroll pane"):
            v = up.queryComponent().getExtents(pyatspi.DESKTOP_COORDS)
            if v.width > 0 and v.height > 0:
                boxes.append((v.x, v.y, v.x + v.width, v.y + v.height))
        up = up.parent
    if not boxes:
        return ()
    x, y = max(b[0] for b in boxes), max(b[1] for b in boxes)
    return x, y, min(b[2] for b in boxes) - x, min(b[3] for b in boxes) - y


class _RowRef:
    """A row of a table. A row on screen is clicked with the mouse on its last cell, as a person does: an app may
    act only on a click (OpenRocket enables "Select motor" when the cell under a motor mount is clicked, not when
    it is selected). A row out of view is selected first, which scrolls it into view."""

    def __init__(self, table: Any, row: int, shift: tuple[int, int] = (0, 0), col: int | None = None) -> None:
        self.table, self.row, self.shift, self.col = table, row, shift, col  # col: a cell of the row, not the row

    def _places(self, view: tuple[int, ...] | None = None) -> tuple[Any, tuple[int, ...]] | None:
        """(the box of its last cell that can be seen, the box of the view the table scrolls in or ()). HomeBank hides
        its last columns: they have a size and no place. A table wider than its view has its last columns beside it: a
        click there would land in another part of the app, or outside its window."""
        import pyatspi

        try:
            t = self.table.queryTable()
            v = _view(self.table) if view is None else view
            drawn = None
            for col in range(max(t.nColumns - 1, 0), -1, -1) if self.col is None else (self.col,):
                ext = t.getAccessibleAt(self.row, col).queryComponent().getExtents(pyatspi.DESKTOP_COORDS)
                if ext.width > 0 and ext.height > 0 and ext.x > NOWHERE:
                    if not v or v[0] <= ext.x + ext.width / 2 < v[0] + v[2]:
                        return ext, v
                    drawn = drawn or (ext, v)
            return drawn
        except Exception:  # noqa: BLE001
            return None

    def box(self, view: tuple[int, ...] | None = None) -> tuple[int, int, int, int] | None:
        """Where it is on the screen, None while it is out of the table's view: a Java table tells a cell's place also
        when it is scrolled away (under the buttons below the table)."""
        places = self._places(view)
        if places is None:
            return None
        ext, v = places
        if v and not v[1] <= ext.y + ext.height / 2 <= v[1] + v[3]:
            return None
        return int(ext.x + self.shift[0]), int(ext.y + self.shift[1]), int(ext.width), int(ext.height)

    def wheel(self) -> None:
        """Brings it into view with the mouse wheel over its table, as a person does: a GTK list does not follow a
        selection that was not made with the mouse or the keys."""
        try:
            rows = self.table.queryTable().nRows
            v = _view(self.table)
        except Exception:  # noqa: BLE001
            return
        if not v or v[2] <= 0 or v[3] <= 0:
            return
        still, was = 0, None
        for _ in range(60):
            if self.box() is not None:
                return
            # GTK does not say where a row out of view is: the first one that shows tells which way to turn.
            top = next((r for r in range(min(rows, 2000)) if _RowRef(self.table, r, self.shift).box() is not None), None)
            still = still + 1 if top == was else 0
            if top is None or still > 3:
                return  # nothing to go by, or the end of the list
            was = top
            xdotool("mousemove", str(int(v[0] + v[2] / 2 + self.shift[0])), str(int(v[1] + v[3] / 2 + self.shift[1])))
            xdotool("click", "5" if self.row > top else "4")
            time.sleep(0.12)

    def select(self) -> bool:
        try:
            t = self.table.queryTable()
            col = max(t.nColumns - 1, 0) if self.col is None else self.col
            return bool(self.table.querySelection().selectChild(t.getIndexAt(self.row, col)))
        except Exception:  # noqa: BLE001
            return False


def _row_elements(table: Any, rows: list[list[str]], at: list[int], window: str, shift: tuple[int, int],
                  screen: tuple[int, int], table_path: str = "0", view: tuple[int, ...] | None = None) -> list[tuple[Element, Any]]:
    """The rows of a table read as a grid, as controls: 'table row' named by its first cells, the rest of the
    row as what it shows, its place that of its last cell."""
    try:
        t = table.queryTable()
        table.querySelection()
    except Exception:  # noqa: BLE001 - a table without a selection: its rows are only read
        return []
    out = []
    for cells, r in list(zip(rows, at, strict=False))[:ROW_ELEMENTS]:
        filled = [c for c in cells if c]
        name = " ".join(filled[:ROW_NAME_CELLS])
        ref = _RowRef(table, r, shift)
        bbox = ref.box(view)
        if bbox is not None and not (bbox[0] < screen[0] and bbox[1] < screen[1]):
            bbox = None
        el = Element(id="", role="table row", name=name, states=_row_states(t, r), bbox=bbox, actions=["click"],
                     path=f"{table_path}.row{r}", window=window, attrs={"detail": " | ".join(filled[ROW_NAME_CELLS:])[:200], "first": next((c for c in filled if re.search(r"[^\W\d_]", c)), filled[0]),
                            "cells": "\n".join(c[:80] for c in filled)})
        out.append((el, ref))
    return out


def _takes_cells(table: Any, at: list[int]) -> bool:
    """Whether a click chooses a cell of this table and not a whole row: the chosen row has cells that are not chosen.
    A table of motors has a row for each configuration and a column for each engine."""
    try:
        t = table.queryTable()
        row = next((r for r in at if t.isRowSelected(r)), None)
        if row is None or t.nColumns < 2:
            return False
        chosen = [t.isSelected(row, c) for c in range(t.nColumns)]
    except Exception:  # noqa: BLE001 - a table that does not tell
        return False
    return any(chosen) and not all(chosen)


def _cell_elements(table: Any, grid: dict[str, Any], at: list[int], window: str, shift: tuple[int, int],
                   screen: tuple[int, int], table_path: str, view: tuple[int, ...] | None) -> list[tuple[Element, Any]]:
    """The cells of a table where a click chooses a cell, as controls: "Order 7, Invoice" is the cell of that row under
    that column. Not those of its first column, which names the row."""
    if not _takes_cells(table, at):
        return []
    named = next((i for i, c in enumerate(grid["columns"]) if c), 0)
    out = []
    t = table.queryTable()
    for cells, r in zip(grid["rows"], at, strict=False):
        for c, column in enumerate(grid["columns"]):
            if not column or c == named or not cells[named] or len(out) >= CELLS_OFFERED:
                continue
            ref = _RowRef(table, r, shift, c)
            bbox = ref.box(view)
            if bbox is not None and not (bbox[0] < screen[0] and bbox[1] < screen[1]):
                bbox = None
            name = f"{cells[named]}, {column}"
            el = Element(id="", role="table row", name=name, states=["selected"] if t.isSelected(r, c) else [], bbox=bbox,
                         actions=["click"], path=f"{table_path}.row{r}.col{c}", window=window,
                         attrs={"detail": cells[c][:200] or "(empty)", "first": name, "column": column})
            out.append((el, ref))
    return out


def _row_states(t: Any, row: int) -> list[str]:
    """["selected"] for a selected row: an app selects the row it just added."""
    try:
        return ["selected"] if t.isRowSelected(row) else []
    except Exception:  # noqa: BLE001 - a table that does not tell
        return []


def _shown_cells(table: Any, rows: int = 80, cols: int = 40) -> list[int]:
    """Child indexes of a large table's cells on screen that hold a value or have the focus.

    Walks the table by row and column from the top left while cells are showing: a sheet scrolled away from A1
    is not read (its first cells are not showing), which only costs the values, never a wrong one."""
    import pyatspi

    try:
        t = table.queryTable()
        ncols = t.nColumns
    except Exception:  # noqa: BLE001 - not a table that tells its cells
        return []
    found: list[int] = []
    hidden = 0  # rows in a row that are not showing: a filter hides some, below the window none shows any more
    for r in range(min(rows, t.nRows)):
        row_shown = False
        for c in range(min(cols, ncols)):
            try:
                cell = t.getAccessibleAt(r, c)
                states = cell.getState()
            except Exception:  # noqa: BLE001
                break
            if not states.contains(pyatspi.STATE_SHOWING):
                break
            row_shown = True
            try:
                text = cell.queryText().getText(0, -1)
            except Exception:  # noqa: BLE001
                text = ""
            if text.strip() or states.contains(pyatspi.STATE_FOCUSED):
                found.append(r * ncols + c)
                if len(found) >= MAX_SHOWN_CELLS:
                    return found
        hidden = 0 if row_shown else hidden + 1
        if hidden > r or hidden > 25:
            break
    return found


CELL_ADDRESS = re.compile(r"^([A-Z]{1,3})([1-9]\d{0,6})$")


def cell_index(address: str) -> tuple[int, int] | None:
    """(row, column) of a cell address from 0: 'A1' is (0, 0), 'AB12' is (11, 27). None for anything else."""
    m = CELL_ADDRESS.match((address or "").strip().upper())
    if not m:
        return None
    col = 0
    for ch in m.group(1):
        col = col * 26 + ord(ch) - ord("A") + 1
    return int(m.group(2)) - 1, col - 1


def range_ends(address: str) -> tuple[tuple[int, int], tuple[int, int]] | None:
    """The first and the last cell of a range: 'B2:D6' is ((1, 1), (5, 3)). None for anything else."""
    a, colon, b = (address or "").partition(":")
    one, two = cell_index(a), cell_index(b)
    if not colon or one is None or two is None:
        return None
    return (min(one[0], two[0]), min(one[1], two[1])), (max(one[0], two[0]), max(one[1], two[1]))


def type_in_cells(text: str) -> None:
    """Types into a sheet from the cell that has the focus: a tab goes to the next column, a line break to the first
    column of the next row. A sheet offers to complete what is typed ("Fo" under "Food"): Delete takes the offer away
    before the cell is left, and does nothing where there is none."""
    rows = text.replace("\r\n", "\n").rstrip("\n").split("\n")
    for row in rows:
        cells = row.split("\t")
        for n, value in enumerate(cells):
            if value:
                xdotool("type", "--delay", "25" if len(rows) == 1 else "12", "--", value)
            xdotool("key", "--clearmodifiers", "Delete", "Tab" if n < len(cells) - 1 else "Return")


def settings_of(app: dict[str, Any]) -> str:
    """The command that writes the settings an app starts with (`prepare` in config/apps.yaml). Tools that were rendered
    before the app had one bring none: then it is the one of the app of that name with the same command."""
    if app.get("prepare"):
        return str(app["prepare"])
    from nightskill.config import load_apps_config

    try:
        known = load_apps_config().get(app.get("name") or "") or {}
    except Exception:  # noqa: BLE001 - the file of apps cannot be read: the app starts with its defaults
        return ""
    return str(known.get("prepare") or "") if known.get("launch") == app.get("launch") else ""


class LinuxAtspiDriver(UIDriver):
    name = "atspi"

    _texts: list[str] = []  # the texts of the last snapshot
    _front = ""  # the title of the window in front in the last snapshot
    _acted = False  # something was done since the last snapshot: what it lists may have moved, or be gone
    _skip_drawn = False  # the snapshot is for a control, not a row: lists the app draws itself are not read (OCR)

    def __init__(self) -> None:
        self._pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="atspi")
        self.app: dict[str, Any] = {}
        self.proc: subprocess.Popen | None = None
        self._last: list[tuple[Element, Any]] = []  # elements of the last snapshot with their accessibles
        self._told_names: dict[tuple[str, str], str] = {}  # the names nameless fields had, by window and path
        self._last_ts = 0.0
        self._tables: list[tuple[Any, str, str]] = []  # spreadsheet tables of the last snapshot: (accessible, path, window)
        self._old_java = False
        self._click_mode = os.environ.get("NIGHTSKILL_CLICK_MODE", "mouse")  # mouse | action

    async def _call(self, fn, *args):  # noqa: ANN001, ANN202
        return await asyncio.get_running_loop().run_in_executor(self._pool, fn, *args)

    @property
    def is_open(self) -> bool:
        """False once the app's launch command ended with an error: the app crashed or was killed (a Java app
        whose accessibility bridge failed). The runtime then starts it again before the next tool, which would
        otherwise look for its controls on an empty screen. A launcher that hands off and exits 0 counts as open."""
        if self.proc is None:
            return True
        code = self.proc.poll()
        return code is None or code == 0

    # Lifecycle -------------------------------------------------------------
    async def launch(self, app: dict[str, Any]) -> None:
        self.app = app
        await self._call(self._launch_sync)

    def _launch_sync(self) -> None:
        self._last, self._last_ts = [], 0.0
        self._settings()
        cmd = self.app["launch"]
        env = {**os.environ, "GTK_MODULES": "gail:atk-bridge", "NO_AT_BRIDGE": "0", "GTK_A11Y": "atspi", **own_tmp(), **links_noted()}
        if (prepare := settings_of(self.app)) and own_home():
            # Settings the app starts with. A failure leaves its defaults, so the app still opens.
            with contextlib.suppress(subprocess.SubprocessError, OSError):
                subprocess.run(["bash", "-c", prepare], env=env, capture_output=True, timeout=20)
        env["JAVA_TOOL_OPTIONS"] = f"{_java_options(env.get('HOME', ''))} {env.get('JAVA_TOOL_OPTIONS', '')}".strip()  # yours, last, win
        if self._old_java:
            env["JAVA_TOOL_OPTIONS"] += f" {OLD_JAVA}"
        err_log = tempfile.TemporaryFile()
        self.proc = subprocess.Popen(
            ["bash", "-lc", cmd],
            env=env,
            cwd=os.environ.get("HOME", "/tmp"),
            stdout=subprocess.DEVNULL,
            stderr=err_log,
            start_new_session=True,
        )
        deadline = time.time() + float(self.app.get("startup_timeout", 20))
        other = 0.0
        while time.time() < deadline:
            app = self._find_app()
            named = app is not None and self._is_named(app)
            other = other or time.time() if not named and self._other_window() else 0.0
            if (named and self._frames()) or (other and time.time() - other > OTHER_NAME_S):
                time.sleep(0.6)
                self._raise_window()
                self._settle_geometry()
                self._answer_startup_question()
                if self._end_first_start():
                    self._launch_sync()
                return
            code = self.proc.poll()
            if code not in (None, 0):
                # The command itself failed (not installed, bad arguments): say so now instead of
                # waiting out the startup timeout. Exit 0 is fine: some launchers hand off and return.
                err_log.seek(0)
                said = err_log.read().decode(errors="replace")
                if "setSecurityManager" in said and OLD_JAVA not in env["JAVA_TOOL_OPTIONS"]:
                    # Written for Java 17 or older (Freeplane 1.7): Java 18 to 23 runs it when it is allowed to set one.
                    env["JAVA_TOOL_OPTIONS"] += f" {OLD_JAVA}"
                    self._old_java = True  # for the next start too
                    self.proc = subprocess.Popen(["bash", "-lc", cmd], env=env, cwd=os.environ.get("HOME", "/tmp"),
                                                 stdout=subprocess.DEVNULL, stderr=err_log, start_new_session=True)
                    continue
                tail = said.strip().splitlines()[-3:]
                raise RuntimeError(
                    f"App '{self.app.get('name')}' could not be started: `{cmd}` exited with code {code}"
                    + (f": {' / '.join(tail)}" if tail else "")
                )
            time.sleep(0.3)
        silent = self._silent_window()
        raise RuntimeError(f"App '{self.app.get('name')}' did not appear on the accessibility bus" + (
            f". {SILENT}: its window {silent!r} is open and tells nothing about its buttons and fields" if silent else ""))

    def _end_first_start(self) -> bool:
        """The very first start of an app in a HOME of nightskill's is not like the others: Freeplane put a read-only help map in
        front of the file, and nightskill stops an app at a reset before it saves that it has been opened, so each start was the
        first one. Its window is closed as a person would, once. Whether the app has ended and is to be opened again."""
        if not own_home() or not self.proc:
            return False
        name = re.sub(r"[^\w.-]+", "-", str(self.app.get("name") or self.app.get("process") or "app"))
        mark = Path.home() / ".local/share/nightskill" / f"started-{name}"
        try:
            if mark.exists():
                return False
            mark.parent.mkdir(parents=True, exist_ok=True)
            mark.touch()
        except OSError:
            return False
        xdotool("key", "--clearmodifiers", "alt+F4")
        end = time.time() + 6
        while time.time() < end:
            if self.proc.poll() is not None and not _group(self.proc.pid) and not self._frames():
                _kept_settings.pop(str(self.app.get("name") or ""), None)  # what it saved now is how it starts from here on
                return True
            time.sleep(0.2)
        # It asked something, or it stays in the background: what a stop at a reset leaves is what there is.
        xdotool("key", "--clearmodifiers", "Escape")
        return False

    def _silent_window(self) -> str:
        """The title of a window the app opened though it is not on the accessibility bus: an app made with an old X toolkit, or
        a game that draws all of it itself."""
        with contextlib.suppress(Exception):
            for wid in xdotool("search", "--onlyvisible", "--name", ".").split():
                kind = _run(["xprop", "-id", wid, "WM_CLASS"]).stdout
                words = {str(self.app.get(k) or "").lower() for k in ("process", "wm_class", "name")} - {""}
                if any(w in kind.lower() for w in words):
                    return xdotool("getwindowname", wid).strip() or str(self.app.get("name"))
        return ""

    def _answer_startup_question(self, wait: float = STARTUP_QUESTION_S) -> None:
        """Escape, the answer that changes nothing, to a question the app asks as it opens, in front of its main
        window: GIMP killed with an image open asks about Image Recovery at its next start, and its menus do
        nothing until the question is gone. Every tool call and every test then failed, and the question stayed,
        as each start was killed again before it was answered. Only a dialog next to a main window gets it: an
        app that is a dialog is left alone."""
        import pyatspi

        def question() -> bool:
            roles = []
            for f in self._frames():
                try:
                    if f.getState().contains(pyatspi.STATE_SHOWING):
                        roles.append(f.getRoleName())
                except Exception:  # noqa: BLE001
                    continue
            return "frame" in roles and any(r in ("dialog", "alert") for r in roles)

        end = time.time() + wait
        answered = 0
        while answered < 2:
            if question():
                self._raise_dialog()
                xdotool("key", "--clearmodifiers", "Escape")
                answered += 1
                time.sleep(0.6)
                end = time.time() + 0.6  # a second question may follow the first
                continue
            if time.time() > end:
                return
            time.sleep(0.2)

    def _raise_dialog(self) -> None:
        """The app's dialog in front, so a key reaches it."""
        wm_class = self.app.get("wm_class") or self.app.get("process")
        if not wm_class:
            return
        try:
            ids = xdotool("search", "--onlyvisible", "--class", wm_class).split()
            active = xdotool("getactivewindow")
        except Exception:  # noqa: BLE001
            return
        if active in ids:
            return  # one of the app's windows has the keyboard: a modal question keeps it
        if ids:
            xdotool("windowactivate", ids[-1])

    def _settle_geometry(self) -> None:
        """Let a new window report where its controls really are.

        Right after it opens, LibreOffice reports its toolbar buttons where they were before the window manager
        framed the window (25 px too high), until the mouse first passes over them: a click at the reported
        place would land on the menu bar and do nothing. The mouse goes once down the window, then out of it.
        """
        if self._click_mode != "mouse":
            return
        for frame in self._frames():
            try:
                import pyatspi

                ext = frame.queryComponent().getExtents(pyatspi.DESKTOP_COORDS)
            except Exception:  # noqa: BLE001
                continue
            if ext.width < 50 or ext.height < 50:
                continue
            x = ext.x + ext.width // 2
            moves = [arg for y in range(ext.y + 10, ext.y + ext.height, 20)
                     for arg in ("mousemove", str(x), str(y), "sleep", "0.02")]
            try:
                xdotool(*moves)
                xdotool("mousemove", str(max(0, ext.x + ext.width - 2)), str(max(0, ext.y + ext.height - 2)))
            except Exception:  # noqa: BLE001 - no pointer to move: nothing to settle
                return
            time.sleep(0.3)
            return

    async def reset(self, hard: bool = False) -> None:
        await self._call(self._reset_sync)

    def _reset_sync(self) -> None:
        process = self.app.get("process")
        stopped = _kill_on_display(process) if process else []
        if self.proc:
            # All the launch command started: a Java app takes a second or two to close, and the window of the old one was
            # taken for the new one's, which then counted as closed.
            stopped = [*stopped, *_group(self.proc.pid)]
            with contextlib.suppress(ProcessLookupError):
                os.killpg(self.proc.pid, 15)
            self.proc.poll()
        time.sleep(0.8)
        _wait_gone(stopped)  # OBS writes its scenes when it ends: after the reset they would be back
        clean_up(self.app)
        self._settings(back=True)
        self._launch_sync()

    def _settings(self, back: bool = False) -> None:
        """Keeps what the settings on this desktop were when the app was opened first, and puts them `back` at a reset: a test that
        chose Catalan left every later one with a menu "Fitxer", and an app that remembers its last view opened in it. Only in a
        HOME of nightskill's, and nothing that is big (a mail folder, a browser profile)."""
        if not own_home():
            return
        name, now = str(self.app.get("name") or ""), settings_files(Path.home())
        if not back:
            _kept_settings.setdefault(name, now)
            return
        was = _kept_settings.get(name)
        if was is None:
            return
        for top in {*was, *now}:
            before, after = was.get(top, {}), now.get(top, {})
            if before is None or after is None:
                continue
            with contextlib.suppress(OSError):
                for file in after.keys() - before.keys():
                    file.unlink(missing_ok=True)
                for file, held in before.items():
                    if after.get(file) != held:
                        file.parent.mkdir(parents=True, exist_ok=True)
                        file.write_bytes(held)

    async def close(self) -> None:
        process = self.app.get("process")
        if process:
            await self._call(_kill_on_display, process)

    # Accessibility tree ----------------------------------------------------
    def _registry(self):  # noqa: ANN202
        import pyatspi

        return pyatspi

    def _find_app(self):  # noqa: ANN202
        """The app on the accessibility bus: by its name, or else the one that our own process started. A Java app
        is named after the first window it opens, and that can be a warning in front of the main window."""
        pyatspi = self._registry()
        desktop = pyatspi.Registry.getDesktop(0)
        ours = None
        for i in range(desktop.childCount):
            try:
                a = desktop.getChildAtIndex(i)
                if a is None or not a.name:
                    continue
            except Exception:  # noqa: BLE001 - an app that just quit is still listed for a moment
                continue
            if self._is_named(a):
                return a
            if ours is None and self._started(a):
                ours = a
        return ours

    def _is_named(self, a: Any) -> bool:
        want = (self.app.get("atspi_name") or self.app.get("process") or "").lower()
        return bool(want) and want in (a.name or "").lower()

    def _other_window(self) -> bool:
        """The app is not there by its name, but it shows a window or a box. A splash screen is neither."""
        return any(f.getRoleName() in ("dialog", "alert", "frame") for f in self._frames())

    def _started(self, a: Any) -> bool:
        """Whether the process that we started, or a child of it, is this app."""
        try:
            pid = int(a.get_process_id())
        except Exception:  # noqa: BLE001
            return False
        return self.proc is not None and pid > 0 and (pid == self.proc.pid or _descends_from(pid, self.proc.pid))

    def _helper_apps(self, main: Any) -> list[Any]:
        """Apps on the bus run by a child process of the app: GIMP's plug-ins (Filters > Artistic > Cartoon,
        every Script-Fu filter) are programs of their own, and their dialogs are their windows, not GIMP's."""
        try:
            root = int(main.get_process_id())
        except Exception:  # noqa: BLE001
            return []
        desktop = self._registry().Registry.getDesktop(0)
        out = []
        for i in range(desktop.childCount):
            try:
                a = desktop.getChildAtIndex(i)
                if a is None:
                    continue
                pid = int(a.get_process_id())
            except Exception:  # noqa: BLE001 - an app that just quit is still listed for a moment
                continue
            # Only one with a window on screen: a plug-in idle between two dialogs (Script-Fu) still answers on
            # the bus, but every call to it waits for a timeout.
            if pid != root and _descends_from(pid, root) and _has_window(pid):
                out.append(a)
        return out

    def _frames(self) -> list[Any]:
        app = self._find_app()
        if app is None:
            return []
        import pyatspi

        frames = []
        for owner in [app, *self._helper_apps(app)]:
            helper = owner is not app
            for i in range(owner.childCount):
                try:
                    w = owner.getChildAtIndex(i)
                except Exception:  # noqa: BLE001
                    continue
                if w is None:
                    continue
                try:
                    states = w.getState()
                    showing = states.contains(pyatspi.STATE_SHOWING)
                    # A Java dialog that was closed stays in the list, neither showing nor visible: the next call then
                    # thought that the app still asks something.
                    gone = not showing and not states.contains(pyatspi.STATE_VISIBLE)
                    if showing or (not helper and not gone and w.getRoleName() in ("frame", "dialog", "window", "alert")):
                        frames.append(w)
                except Exception:  # noqa: BLE001 - a window that closed while it was listed
                    continue
        return frames + self._loose_menus(app)

    def _loose_menus(self, app: Any) -> list[Any]:
        """The open menus that belong to no window. Qt leaves them out of the app's windows (the menu of OBS's Add
        button, a context menu), and only the event that says one is shown leads to it."""
        if not toolkit_name(app).lower().startswith("qt"):
            return []
        import pyatspi
        from gi.repository import GLib

        if self.__dict__.get("_menus") is None:
            self._menus: list[Any] = []

            def shown(event: Any) -> None:
                try:
                    if event.detail1 and event.source.getRoleName() == "popup menu":
                        self._menus.append(event.source)
                except Exception:  # noqa: BLE001, S110 - it closed at once
                    pass
            pyatspi.Registry.registerEventListener(shown, "object:state-changed:showing")
        context = GLib.MainContext.default()
        for _ in range(500):  # the events that came since the last look
            if not context.iteration(False):
                break
        still = []
        for menu in self._menus:
            try:
                if menu.getState().contains(pyatspi.STATE_SHOWING) and menu.childCount and menu not in still \
                        and _parent_role(menu) not in ("menu", "menu item"):  # that one is read with its menu bar
                    still.append(menu)
            except Exception:  # noqa: BLE001 - it closed
                continue
        self._menus = still
        return list(still)

    def _raise_window(self) -> None:
        wm_class = self.app.get("wm_class") or self.app.get("process")
        if wm_class:
            ids = xdotool("search", "--onlyvisible", "--class", wm_class).split()
            if not ids:
                return
            try:
                active = xdotool("getactivewindow")
            except Exception:  # noqa: BLE001
                active = ""
            # Already in front: activating again would break the keyboard grab of an open
            # popup menu, so Escape or arrow keys would not reach it.
            if active not in ids:
                xdotool("windowactivate", ids[-1])

    async def snapshot(self) -> Snapshot:
        # A dialog that closes while its tree is read leaves objects that no longer exist ("object ... does
        # not exist"): the next read sees the screen as it is now.
        for attempt in range(3):
            try:
                return await self._call(self._look_sync)
            except Exception:  # noqa: BLE001
                if attempt == 2:
                    raise
                await asyncio.sleep(0.4)
        raise AssertionError("unreachable")

    def _look_sync(self) -> Snapshot:
        self._rest()
        snap = self._snapshot_sync()
        for _ in range(BUSY_LOOKS):
            if (proc := self.__dict__.get("proc")) is None or proc.poll() is not None or snap.windows:
                break
            time.sleep(0.5)  # an app that fills a long list as its window opens answers nothing, not even its name
            snap = self._snapshot_sync()
        # An advertisement or a tip of the day comes up at any time, is nothing anybody asked for, and hides what the last
        # action did: whoever learned PDF Studio Viewer took its news for the answer of a search.
        for _ in range(in_the_way.MAX_POPUPS):
            if not (window := self._advert()) or self._close_news(window):
                break
            snap = self._snapshot_sync()
        return snap

    def _advert(self) -> str:
        """The window of the app that offers not to be shown again, "" without one."""
        shown = self.__dict__.get("_last") or []
        return next((e.window for e, _ in shown if e.role == "check box" and e.window and in_the_way.NOT_AGAIN.search(e.name)
                     and any(o.window != e.window for o, _ in shown)), "")

    # Waiting for the app ---------------------------------------------------
    def _screen(self) -> Still:
        """What watches the screen (see still.py). Made in the thread that uses it: a display connection is its own."""
        if self.__dict__.get("_still") is None:
            self._still = Still(_Screen().picture, lambda s: time.sleep(s))
        return self._still

    def _done(self, limit: float) -> None:
        """An action was sent: goes on once the app is done with it, after `limit` seconds at the latest."""
        self._acted = True
        self._screen().acted(limit)
        self._screen().wait(idle=IDLE_S, answers=self._answers)

    def _opened(self) -> None:
        """After a click on what may open a window (a button, a menu item): until the app's windows change, or for as
        long as the step always waited. A form may come a moment after the button is drawn as pressed, and the field
        or button that the next step names may be in the window behind it too."""
        screen = self._screen()
        while screen.left() > 0:
            try:
                if self._windows_now(frames := self._frames()) != self.__dict__.get("_windows_seen"):
                    screen.wait(answers=self._answers)  # what the new window shows
                    self._show_path_box(frames)
                    return
            except Exception:  # noqa: BLE001 - a window closed while it was asked
                pass
            time.sleep(0.03)

    def _show_path_box(self, frames: list[Any]) -> None:
        """GTK 3 opens "Open file" without the box a path is typed into, and no setting changes that: only Ctrl+L brings it. No tool
        that opens a file or puts a picture in could be learned. A dialog that saves has a box for the name already."""
        for frame in frames:
            if _role(frame) == FILE_CHOOSER and _active(frame) and toolkit_name(frame).lower().startswith("gtk") and not _has_text_box(frame):
                xdotool("key", "--clearmodifiers", "ctrl+l")
                self._screen().wait(answers=self._answers)
                return

    def _rest(self) -> None:
        """Before rows or the whole screen are read: until the last action's changes are over (see still.REST_S)."""
        if self._acted:
            self._screen().wait(quiet=REST_S)

    def _answers(self) -> None:
        """Comes back when the app's own loop is free again: the toolkits answer the bus from the loop that also
        handles a click."""
        try:
            for frame in self._frames():
                frame.getState()
        except Exception:  # noqa: BLE001 - the window closed: an answer too
            pass

    @staticmethod
    def _windows_now(frames: list[Any]) -> list[tuple]:
        """The app's windows, where they are and which has the keyboard, to tell whether one opened or closed."""
        return [(_extents(f), _active(f)) for f in frames]

    def _in_place(self, selector: dict[str, Any]) -> tuple[Element | None, Any]:
        """The field or button a selector names, when it is where the last snapshot saw it: the same windows are open,
        and the app reports the same name and place for it. Then only this one control is read again, not the whole
        window: a form's fields are filled one after the other, and the window stays as it is. None for anything
        else (a row, a menu, two controls with one name): the screen is read."""
        role, name = selector.get("role"), selector.get("name")
        if role not in IN_PLACE_ROLES or not name:
            return None, None
        front = [p for p in self._last if p[0].window == self._front]
        found = [p for p in front if p[0].role == role and name in (p[0].name, p[0].attrs.get("plain"))]
        if len(found) != 1 or any(e.role in MENU_ITEM_ROLES for e, _ in self._last):
            return None, None
        el, acc = found[0]
        told = self.__dict__.get("_reported", {}).get(el.path)
        if told is None or el.bbox is None:
            return None, None
        import pyatspi

        try:
            if self._windows_now(self._frames()) != self._windows_seen:
                return None, None
            states = acc.getState()
            while not states.contains(pyatspi.STATE_SENSITIVE) and self._screen().left() > 0:
                time.sleep(0.02)  # a button that the last step makes available: a click before that does nothing
                states = acc.getState()
            if acc.getRoleName() != role or (acc.name or "").strip() != told[0] or not states.contains(pyatspi.STATE_SHOWING):
                return None, None
            moved = (el.bbox[0] - told[1][0], el.bbox[1] - told[1][1])
            now = self._element(acc, role, name, states, el.path, el.window, *_screen_size(), moved)
        except Exception:  # noqa: BLE001 - it is gone
            return None, None
        if now is None or now.bbox != el.bbox:
            return None, None
        now.id, now.attrs = el.id, el.attrs
        self._last = [(now, acc) if p[0] is el else p for p in self._last]
        return now, acc

    def _refresh(self, role: str | None) -> None:
        """The screen read again for an action on a control of this role."""
        self._skip_drawn = bool(role) and role not in SCROLLED_ROLES
        if role not in IN_PLACE_ROLES:
            self._rest()
        try:
            self._snapshot_sync()
        finally:
            if self._skip_drawn:
                self._skip_drawn, self._acted = False, True  # without the rows: whoever needs them reads again

    def _snapshot_sync(self) -> Snapshot:
        import pyatspi

        w, h = _screen_size()
        snap = Snapshot(app=self.app.get("name", ""), driver=self.name, screen=(w, h))
        frames = self._frames()
        if not frames:
            snap.error = "application window not found on the accessibility bus"
            self._last = []
            return snap
        pairs: list[tuple[Element, Any]] = []
        tables: list[tuple[Any, str, str]] = []
        texts: list[str] = []
        grids: list[dict[str, Any]] = []  # the tables on screen, as columns and rows (see _table_grid)
        counter = 0
        active_title = ""
        popups = _Popups(_window_classes(self.app))
        menu_shifts: dict[tuple[str, int], tuple[int, int]] | None = None  # Java apps: see _java_menu_shifts
        # For the position check (_position_check): the controls that show their name, with their boxes as
        # reported, the menus they may be in, and each window's place.
        named: list[tuple[str, str, tuple[int, int, int, int]]] = []
        groups: dict[str, str] = {}  # the named panels of the windows, by their paths
        dialogs: set[str] = set()
        said: list[tuple[str, tuple[int, int, int, int]]] = []  # short texts and where they are (_name_fields)
        changing: set[str] = set()  # those that are no label: a page, a list of results
        loose: list[tuple[Element, Any]] = []  # labels of a Java window, some of which may be entries to click (_entries)
        menu_paths: set[str] = set()
        window_keys: dict[int, tuple] = {}
        told_in: dict[str, list[str]] = {}  # what each message box says ("The payee already exists")
        views: dict[str, tuple[int, ...]] = {}  # the part of the screen each table shows in, by its path
        small: list[tuple[Any, dict[str, Any], list[int], str, str, tuple[int, int]]] = []  # the other tables (_unseen_cell)
        long: list[tuple[Any, str, str, tuple[int, int]]] = []  # lists that show some of their rows (_row_out_of_view)
        blind: list[tuple[Any, str, str, str, tuple[int, int]]] = []  # lists that do not tell their rows (_drawn_rows)
        reported: dict[str, tuple[str, tuple[int, int, int, int]]] = {}  # name and place as the app tells them (_in_place)
        self._show_question(frames)
        for fi, frame in enumerate(frames):
            try:
                title = frame.name or ""
            except Exception:  # noqa: BLE001 - the window closed while it was read
                continue
            if _role(frame) == "popup menu":
                title = active_title or (snap.windows[0] if snap.windows else "")  # no window: it is drawn over one
            else:
                snap.windows.append(title)
            try:
                if frame.getState().contains(pyatspi.STATE_ACTIVE):
                    active_title = title
            except Exception:  # noqa: BLE001
                pass
            place, boxed = _extents(frame), _role(frame) in ("dialog", "alert")
            if boxed:
                dialogs.add(title)
            if place and place[2] > 0 and boxed and (place[1] + place[3] > h or place[0] + place[2] > w):
                self.__dict__.setdefault("_cut_off", set()).add(title)  # taller than the screen: its OK is out of sight
            kit = toolkit_name(frame)
            # The explorer and codegen read lessons for apps built with the same toolkit (memory/lessons.py).
            snap.toolkit = snap.toolkit or kit
            java = _is_java(frame, kit)
            if java and menu_shifts is None:
                menu_shifts = _java_open_menus(frames, frame)
            stack = [(frame, f"{fi}", 0, "", self._frame_shift(frame, title) if java else (0, 0), False, False)]
            window_keys[fi] = ("window", title, _extents(frame), stack[0][4])
            try:
                box = told_in.setdefault(title, []) if frame.getRoleName() == "alert" else None
            except Exception:  # noqa: BLE001
                box = None
            seen = 0
            while stack and seen < MAX_NODES:
                acc, path, depth, parent_role, shift, in_tree, in_table = stack.pop()
                seen += 1
                try:
                    role = acc.getRoleName()
                    state_set = acc.getState()
                    showing = state_set.contains(pyatspi.STATE_SHOWING)
                    name = (acc.name or "").strip()
                except Exception:  # noqa: BLE001
                    continue
                if depth > 0 and not showing:
                    if in_tree and role != "tree":
                        # A tree row scrolled out of view: the rows under it can still be on screen (a rocket's
                        # parts under its name at the top). Not listed itself, but its rows are read.
                        _push_children(stack, acc, path, depth, role, shift, in_table)
                        continue
                    if parent_role != "menu" or not _open_menu_item(acc, state_set, popups):
                        continue
                told, tooltip = name, ""
                plain = _plain_button(acc, name, state_set) if role == "section" and kit == "Chromium" else ""
                if plain:
                    role, name = "push button", plain
                if role == DOCUMENT_ROLE:
                    name = "Document"  # its name is the file name, which changes on save: one stable name
                drop_down = _drop_down(acc) if role == "toggle button" and not name else None
                if drop_down is not None:
                    role, name = "combo box", _label_of(drop_down).rstrip(": ") or _label_left(acc)
                if not name and role in ACTIONABLE_ROLES:
                    # The label drawn beside a field before a neighbour's: HomeBank's payee name was called "Payment"
                    # after the combo box next to it in the tree, and a tool that set one would have typed in the other.
                    if role == "text" and _role(frame) == FILE_CHOOSER and kit.lower().startswith("gtk") and not _label_of(acc):
                        name = PATH_BOX  # it stands beside the list of places, and took the name of one ("Recent")
                    # A field for a password too: KeePassXC's two were both called by the tooltip they share.
                    fills = role in FORM_FIELD_ROLES or role == "password text"
                    beside = name or _label_left(acc) if fills and not java and not _label_of(acc) else ""
                    name = beside or _labelled_by(acc) or _described(acc)
                    if name and role in ("text", "password text") and len(tip := _described(acc)) >= CUT_NAME and tip != name:
                        tooltip = tip  # a tool learned before the label was read still finds the field by it
                    if not name and java and role in FORM_FIELD_ROLES:
                        name = _label_before(acc)
                if java and role in (*FORM_FIELD_ROLES, "check box", "combo box") and _is_tooltip(name):
                    tooltip = name  # tools learned before the label was read still find the field by it
                    name = (_label_before(acc) if role != "check box" else "") or _plain(name)
                options = (_combo_options(acc) or _menu_options(acc)) if role == "combo box" else []
                shown = ""
                if options and (not name or name in options or not java) and (
                        label := _label_before(acc) if java else _label_of(acc).rstrip(": ")) and label != name:
                    # A combo box is named after the option it shows ("Ogive"; GTK too: "(no type)"): a tool that
                    # picked another one would no longer find it. Its label names it, the option is its value.
                    tooltip, shown, name = name, name, label
                if in_tree and role == "panel" and not name and (row := _tooltip_title(acc)):
                    role, name = "tree item", row  # a Java tree row: its renderer is a nameless panel (see _tooltip_title)
                el = self._element(acc, role, name, state_set, path, title, w, h, shift)
                if el is not None and el.bbox and role == "table cell" and (v := views.get(path.rpartition(".")[0])) and not (
                        v[0] <= el.bbox[0] - shift[0] + el.bbox[2] / 2 < v[0] + v[2]):
                    el.bbox = None  # beside its view: another part of the app is drawn at that place
                if role == "panel" and name and parent_role == SLIDE_ROLE and (words := _box_text(acc)) is not None:
                    # A box of a slide: written into like a field, once a double click has opened it.
                    el = self._element(acc, "text", name, state_set, path, title, w, h, shift)
                    if el is not None and el.bbox:
                        el.value, el.actions, el.attrs["box"] = words or None, ["type", "click"], "slide"
                        # Its first line: an empty box has buttons in the middle (insert a table, a picture).
                        el.bbox = (*el.bbox[:3], min(el.bbox[3], 40))
                    else:
                        el = None
                if el is not None and role in ("spin button", "text", "entry") and (unit := _unit_after(acc)):
                    el.attrs["unit"] = unit
                if el is not None and drop_down is not None and el.bbox:
                    el.value = self._drawn_value(el.bbox) or None
                if el is not None and tooltip:
                    el.attrs["tooltip"] = tooltip
                if el is not None and el.actions and 0 < len(name) <= 2 and role in FORM_FIELD_ROLES and (tip := _described(acc)):
                    el.attrs["hint"] = tip  # "O" says nothing, and its tooltip "Opacity"
                if el is not None and options:
                    el.value = shown or el.value
                    el.attrs["options"] = " | ".join(options[:60])
                if el is not None and role == "menu item" and _has_submenu(acc):
                    el.role = "menu"  # Qt calls the menus of its menu bar, and the entries that open another menu, items too
                if role in ("menu", "popup menu"):
                    menu_paths.add(path)
                if name and depth and len(name) <= 40 and role in GROUP_ROLES:
                    groups[path] = name
                if el is not None and el.bbox is not None and role in position_check.TEXT_SHOWN_ROLES and (
                        name or el.value):
                    named.append((path, name or el.value or "", el.bbox))
                if el is not None:
                    if el.actions:
                        counter += 1
                        el.id = f"e{counter}"
                        pairs.append((el, acc))
                        if role in IN_PLACE_ROLES and el.bbox is not None:
                            x, y, *size = el.bbox
                            reported[path] = (told, (x - shift[0], y - shift[1], size[0], size[1]))
                    elif role in TEXT_ROLES and (el.value or name) and not in_table:
                        txt = el.value or name
                        if java and role == "label" and el.bbox and name:
                            loose.append((el, acc))
                        if el.bbox and len(txt) <= 40:
                            said.append((txt, el.bbox))
                            if role != "label":
                                changing.add(txt)
                        if box is not None and txt not in box:
                            box.append(txt)
                        if txt not in texts:
                            texts.append(txt)
                if role in ("list", "tree") and showing and _tells_no_rows(acc):
                    blind.append((acc, path, role, title, shift))
                # A table read as its rows: as texts, its cells lost every repeated value ("17.8 m/s" in two rows)
                # and the columns of the rows after it shifted.
                grid = _table_grid_at(acc) if role in TABLE_ROLES and not in_table and len(grids) < MAX_TABLES else None
                if grid:
                    at = grid.pop("_at")
                    grid["window"] = title
                    grids.append(grid)
                    try:
                        views[path] = _view(acc)  # asked once for all its rows and cells
                    except Exception:  # noqa: BLE001
                        views[path] = ()
                    if "of" not in grid:
                        small.append((acc, grid, at, path, title, shift))
                    else:
                        long.append((acc, path, title, shift))
                        texts.append(f"{grid['of']} rows in the list, {grid['first']} to {grid['first'] + len(at) - 1} are shown")
                    for el_row in [*_row_elements(acc, grid["rows"], at, title, shift, (w, h), path, views[path]),
                                   *_cell_elements(acc, grid, at, title, shift, (w, h), path, views[path])]:
                        counter += 1
                        el_row[0].id = f"e{counter}"
                        pairs.append(el_row)
                if depth < MAX_DEPTH and not plain:  # its caption is its name now, no text of its own
                    try:
                        n = acc.childCount
                    except Exception:  # noqa: BLE001
                        n = 0
                    # Large tables and lists: cap children so a 10k row view cannot blow up the snapshot.
                    children = list(range(min(n, 200)))
                    if role == "table" and n > 200 and grid:
                        children = []  # a long list: its rows in view are read already
                    elif role == "table" and n > 200:
                        tables.append((acc, path, title))
                        # A spreadsheet's table has a child for every cell of the sheet: the first 200 are its first
                        # row. The cells on screen that hold a value, and the cursor's cell, are read too: they are
                        # where a spreadsheet shows what a tool did.
                        children += [i for i in _shown_cells(acc) if i not in children]
                    inner = shift
                    if java and menu_shifts and role in ("menu", "popup menu"):
                        inner = menu_shifts.get(_items_key(acc), shift)
                    tree = in_tree or role == "tree"
                    table = in_table or bool(grid)
                    for ci in reversed(children):
                        try:
                            child = acc.getChildAtIndex(ci)
                        except Exception:  # noqa: BLE001
                            continue
                        if child is not None:
                            stack.append((child, f"{path}.{ci}", depth + 1, role, inner, tree, table))
        _name_fields([p[0] for p in pairs], said)
        _name_captioned([p[0] for p in pairs], said)
        _keep_names([p[0] for p in pairs], self.__dict__.setdefault("_told_names", {}), changing)
        for el, acc in _entries(loose, [p[0] for p in pairs]):
            counter += 1
            el.id, el.actions = f"e{counter}", ["click"]
            pairs.append((el, acc))
        self._position_check([p[0] for p in pairs], named, menu_paths, window_keys, (w, h))
        snap.window_title = active_title or (snap.windows[-1] if snap.windows else "")
        self._front = snap.window_title
        # Only of the window in front, and with no menu open: what covers a list would be read as its rows.
        if blind and not self._skip_drawn and not any(e.role in MENU_ITEM_ROLES for e, _ in pairs):
            for acc, path, role, title, shift in blind:
                for el in self._drawn_rows(acc, path, role, title, shift, (w, h)) if title == self._front else []:
                    counter += 1
                    el.id = f"e{counter}"
                    pairs.append((el, acc))
        if "" in snap.windows and not any(e.window == "" for e, _ in pairs):
            for el in self._drawn_menu([e.bbox for e, _ in pairs if e.bbox and e.role in MENU_ITEM_ROLES]):
                counter += 1
                el.id = f"e{counter}"
                pairs.append((el, None))
        if snap.window_title not in dialogs and not any(e.role in MENU_ITEM_ROLES for e, _ in pairs):
            for el in self._drawn_labels([p[0] for p in pairs], [n[2] for n in named], snap.window_title):
                counter += 1
                el.id = f"e{counter}"
                pairs.append((el, None))
        pairs = _without_frame(pairs)
        snap.elements = [p[0] for p in pairs]
        _number_boxes(snap.elements)
        name_apart(snap.elements, groups)
        snap.texts = self._texts = texts[:60]
        snap.tables = grids
        snap.messages = told_in.get(snap.window_title, [])[:4]
        self._last, self._last_ts = pairs, time.time()
        self._acted = False
        self._reported, self._windows_seen = reported, self._windows_now(frames)
        self._tables, self._long, self._small = tables, long, small
        return snap

    def _drawn_labels(self, elements: list[Element], named: list[tuple[int, int, int, int]], window: str) -> list[Element]:
        """The captions of a toolbar the tree knows nothing about (see drawn_labels), read again only when its picture
        changed."""
        known = [e.bbox for e in elements if e.bbox] + named
        if not known or min(b[1] for b in known) < drawn_labels.LEAST_HEIGHT or shutil.which("tesseract") is None:
            return []
        front, box = _front_window()
        if box is None or front != window:
            return []
        strip = drawn_labels.strip(box, known)
        return self._captions(strip, "push button", "0.label", window) if strip else []

    def _drawn_menu(self, items: list[tuple[int, int, int, int]]) -> list[Element]:
        """The entries of an open menu that has a window of its own and nothing in the tree (the Layout menu of PDF Studio
        Viewer's ribbon)."""
        wm_class = self.app.get("wm_class") or self.app.get("process")
        if not wm_class or shutil.which("tesseract") is None or shutil.which("xwininfo") is None:
            return []
        out: list[Element] = []
        with contextlib.suppress(Exception):  # it closed while it was looked at
            for wid in xdotool("search", "--onlyvisible", "--class", wm_class).split()[:12]:
                told = _run(["xwininfo", "-id", wid]).stdout
                if "Override Redirect State: yes" not in told:
                    continue
                nums = [int(re.search(rf"{k}:\s+(-?\d+)", told)[1]) for k in ("Absolute upper-left X", "Absolute upper-left Y", "Width", "Height")]
                box = (nums[0], nums[1], nums[2], nums[3])
                if box[2] >= 30 and box[3] >= 30 and not any(box[0] <= x < box[0] + box[2] and box[1] <= y < box[1] + box[3] for x, y, _, _ in items):
                    out += self._captions(box, "menu item", f"0.menu{len(out)}.label", "", least=2)
        return out

    def _captions(self, box: tuple[int, int, int, int], role: str, path: str, window: str, least: int = drawn_labels.LEAST_LABELS) -> list[Element]:
        image = _grab(*box)
        if image is None:
            return []
        cache = self.__dict__.setdefault("_labels_read", {})
        key = (box, hash(image.tobytes()))
        if key not in cache:
            if len(cache) > 40:
                cache.clear()
            cache[key] = drawn_labels.read_labels(image, box[:2], least)
        return [Element(id="", role=role, name=name, bbox=place, actions=["click"], path=f"{path}{i}", window=window,
                        attrs={"seen": "on the screen"}) for i, (name, place) in enumerate(cache[key])]

    def _drawn_rows(self, acc: Any, path: str, role: str, window: str, shift: tuple[int, int],
                    screen: tuple[int, int]) -> list[Element]:
        """The rows of a list or tree the app draws itself (see drawn_rows), read again only when its picture on
        the screen changed."""
        box = _visible_box(acc, screen)
        if box is None or box[2] < 40 or box[3] < 16:
            return []
        at = (box[0] + shift[0], box[1] + shift[1])
        image = _grab(at[0], at[1], box[2], box[3])
        if image is None:
            return []
        cache = self.__dict__.setdefault("_rows_read", {})
        key = (at, image.size, hash(image.tobytes()))
        if cache.get(path, (None, None))[0] != key:
            cache[path] = (key, drawn_rows.read_rows(image, at, whole_lines=role == "tree"))
        kind = "tree item" if role == "tree" else "list item"
        return [Element(id="", role=kind, name=name, bbox=place, actions=["click"], path=f"{path}.drawn{i}",
                        window=window, attrs={"drawn": "1"}) for i, (name, place) in enumerate(cache[path][1])]

    def _cell(self, address: str) -> tuple[Element | None, Any]:
        """A sheet's cell by its address, when it is on screen; for a range ('B2:D6') its first one. A snapshot lists
        only the cells of a sheet that hold a value (and its first row): an empty cell is reached by its row and
        column, so a tool can select or fill any cell it can see."""
        import pyatspi

        ends = range_ends(address)
        rc = ends[0] if ends else cell_index(address)
        if rc is None:
            return None, None
        w, h = _screen_size()
        for table, path, window in self._tables:
            try:
                t = table.queryTable()
                if rc[0] >= t.nRows or rc[1] >= t.nColumns:
                    continue
                cell = t.getAccessibleAt(*rc)
                states = cell.getState()
                if not states.contains(pyatspi.STATE_SHOWING):
                    continue
                el = self._element(cell, "table cell", (cell.name or "").strip() or address.upper(), states,
                                   f"{path}.{rc[0] * t.nColumns + rc[1]}", window, w, h,
                                   self.__dict__.get("_window_shifts", {}).get(window, (0, 0)))
            except Exception:  # noqa: BLE001 - the sheet closed or scrolled while it was read
                continue
            if el is not None and el.bbox is not None:
                return el, cell
        return None, None

    def _frame_shift(self, frame: Any, title: str) -> tuple[int, int]:
        """What to add to the positions a Java window reports (see _x_shift), read again every few seconds and when
        the window reports another place."""
        cache = self.__dict__.setdefault("_shifts", {})
        hit, place = cache.get(title), _extents(frame)
        if hit and hit[2] == place and time.time() - hit[0] < FRAME_SHIFT_TTL:
            return hit[1]
        shift = _x_shift(frame, title)
        cache[title] = (time.time(), shift, place)
        return shift

    def _position_check(self, elements: list[Element], named: list[tuple[str, str, tuple[int, int, int, int]]],
                        menu_paths: set[str], window_keys: dict[int, tuple], screen: tuple[int, int]) -> None:
        """Moves the elements of a window, or of a menu open in it, that the screen shows off their reported boxes
        (see _checked_shifts). A menu's items are checked on their own: a toolkit can draw them off (Java did)
        while the window around them is right."""
        shown: dict[tuple[int, str], list[tuple[str, tuple[int, int, int, int]]]] = {}
        for path, name, box in named:
            shown.setdefault(_check_group(path, menu_paths), []).append((name, box))
        group_keys = {(fi, ""): key for fi, key in window_keys.items()}
        window_shifts: dict[str, tuple[int, int]] = {}
        shifts = self._checked_shifts(shown, group_keys, screen)
        if shifts:
            for el in elements:
                move = shifts.get(_check_group(el.path, menu_paths))
                if move is not None and el.bbox is not None:
                    el.bbox = (el.bbox[0] + move[0], el.bbox[1] + move[1], el.bbox[2], el.bbox[3])
            window_shifts = {window_keys[g[0]][1]: move for g, move in shifts.items() if not g[1]}
        self._window_shifts = window_shifts

    def _checked_shifts(self, shown: dict[tuple[int, str], list[tuple[str, tuple[int, int, int, int]]]],
                        group_keys: dict[tuple[int, str], tuple], screen: tuple[int, int]) -> dict[
            tuple[int, str], tuple[int, int]]:
        """What to add to the positions of each window and open menu, from the position check (position_check).

        A window is checked once per place and size, a menu once per opening: the OCR of the screen it takes is
        about half a second. A check that found too few names to tell is tried again a few times (the window may
        not be drawn yet), and a shift is checked again now and then (an app can fix its positions itself, as
        LibreOffice's toolbars do once the mouse passes over them). No screenshot or no tesseract: no check."""
        if not position_check.enabled():
            return {}
        cache: dict[tuple, tuple[tuple[int, int] | None, int, float]] = self.__dict__.setdefault("_checks", {})
        if len(cache) > CHECK_CACHE_MAX:
            cache.clear()
        now = time.time()
        keyed: dict[tuple[int, str], tuple] = {}
        todo = []
        for group, controls in shown.items():
            win = group_keys.get((group[0], ""))
            if win is None or sum(position_check.usable_name(n) for n, _ in controls) < position_check.MIN_AGREE:
                continue  # too few names to agree on anything: no screenshot for it
            key = win if not group[1] else ("menu", win[1], group[1], tuple(controls))
            keyed[group] = key
            hit = cache.get(key)
            if hit is None or (hit[0] is not None and now - hit[2] > SHIFT_RECHECK_S) or (
                    hit[0] is None and hit[1] < CHECK_TRIES and now - hit[2] > CHECK_RETRY_S):
                todo.append(group)
        if todo:
            words = _screen_words()
            if words is not None:
                again: list[position_check.Word] | None = None
                for group in todo:
                    key, controls = keyed[group], shown[group]
                    verdict = position_check.check_positions(controls, words, screen)
                    shift = verdict.shift
                    if shift is not None:
                        # A second look a moment later: a menu that was still sliding open is drawn somewhere else.
                        if again is None:
                            time.sleep(SECOND_LOOK_S)
                            again = _screen_words() or []
                        second = position_check.position_shift(controls, again, screen)
                        if second is None or max(abs(second[0] - shift[0]), abs(second[1] - shift[1])) > \
                                position_check.TOLERANCE:
                            shift = None
                    prior = cache.get(key)
                    # Settled when the boxes proved right or a shift was seen twice; else looked at again later.
                    settled = verdict.right or shift is not None
                    tries = CHECK_TRIES if settled else (prior[1] + 1 if prior else 1)
                    if shift is not None and (prior is None or prior[0] != shift):
                        log.info("position_shift window=%s menu=%s dx=%s dy=%s matches=%s agree=%s", key[1], bool(group[1]),
                                 shift[0], shift[1], verdict.matches, verdict.agree)
                    cache[key] = (shift, tries, now)
        out = {}
        for group, key in keyed.items():
            hit = cache.get(key)
            if hit is not None and hit[0] is not None:
                out[group] = hit[0]
        return out

    def _drawn_value(self, box: tuple[int, int, int, int]) -> str:
        """What a drop-down list shows, read from the screen when the app does not tell it; "" without tesseract."""
        if shutil.which("tesseract") is None:
            return ""
        try:
            import mss
            from PIL import Image

            with mss.mss() as sct:
                raw = sct.grab({"left": box[0], "top": box[1], "width": box[2], "height": box[3]})
        except Exception:  # noqa: BLE001 - no display to grab
            return ""
        seen = self.__dict__.setdefault("_drawn_values", {})
        key = hashlib.sha1(raw.bgra, usedforsecurity=False).digest()
        if key not in seen:
            img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
            img = img.crop((3, 3, max(4, img.width - 28), max(4, img.height - 3)))  # without the frame and the arrow
            words = position_check.ocr_words(img.resize((img.width * 3, img.height * 3)), mode="7", sure=30) or []
            seen[key] = " ".join(w.text for w in sorted(words, key=lambda w: w.box[0]))
        return seen[key]

    def _element(self, acc, role, name, state_set, path, window, sw, sh, shift=(0, 0)) -> Element | None:  # noqa: ANN001, PLR0913
        import pyatspi

        states = []
        for st, label in (
            (pyatspi.STATE_FOCUSED, "focused"),
            (pyatspi.STATE_CHECKED, "checked"),
            (pyatspi.STATE_SELECTED, "selected"),
            (pyatspi.STATE_EXPANDED, "expanded"),
            (pyatspi.STATE_EDITABLE, "editable"),
        ):
            if state_set.contains(st):
                states.append(label)
        if not state_set.contains(pyatspi.STATE_SENSITIVE):
            states.append("insensitive")
        bbox = None
        try:
            comp = acc.queryComponent()
            ext = comp.getExtents(pyatspi.DESKTOP_COORDS)
            x, y = ext.x + shift[0], ext.y + shift[1]
            if ext.width > 0 and ext.height > 0 and x < sw and y < sh and x + ext.width > 0:
                bbox = (int(x), int(y), int(ext.width), int(ext.height))
        except Exception:  # noqa: BLE001
            pass
        beyond = bbox is None and role in ("push button", "check box", "radio button") and window in self.__dict__.get("_cut_off", ())
        value = None
        try:
            ti = acc.queryText()
            if ti.characterCount:
                value = ti.getText(0, min(ti.characterCount, 400)).strip() or None
        except Exception:  # noqa: BLE001
            pass
        actions: list[str] = []
        if role == DOCUMENT_ROLE:
            # A word processor's page (LibreOffice Writer): the text lives in its paragraphs, and it is
            # written into like a text field. Without this the agent never sees where to type.
            if "editable" not in states or bbox is None:
                return None
            value = _document_text(acc) or None
            # LibreOffice leaves SENSITIVE off the page although it takes text: not a disabled control.
            states = [s for s in states if s != "insensitive"]
            return Element(id="", role="text", name=name, value=value, states=states, bbox=bbox,
                           actions=["type", "click"], path=path, window=window)
        if role in ACTIONABLE_ROLES and bbox is not None:
            if role in ("text", "entry", "password text", "textbox") and "editable" in states:
                actions = ["type", "click"]
            elif role in ("text",) and "editable" not in states:
                actions = []
            elif role in ("combo box",):
                actions = ["click", "select"]
            else:
                actions = ["click"]
        if beyond and name and state_set.contains(pyatspi.STATE_SHOWING):
            actions = ["click"]  # below the edge of the screen: pressed through the accessibility tree (see _click)
        if not actions and not (role in TEXT_ROLES and (value or name)):
            return None
        if role == "text" and "editable" not in states and not (value or name):
            return None
        return Element(
            id="",
            role=role,
            name=name,
            value=value,
            states=states,
            bbox=bbox,
            actions=actions,
            path=path,
            window=window,
        )

    # Actions --------------------------------------------------------------
    async def act(self, action: Action) -> ActionResult:
        return await self._call(self._act_sync, action)

    def _find(self, selector: dict[str, Any]) -> Element | None:
        """The control a selector names, in the window in front before the ones behind it: "Allianz" is a row of the
        payees window just opened and of the main window's list, and the one behind takes no click."""
        shown = [p[0] for p in self._last]
        return resolve_selector([e for e in shown if e.window == self._front] + [e for e in shown if e.window != self._front],
                                selector)

    def _resolve(self, action: Action) -> tuple[Element | None, Any]:
        if (action.selector or {}).get("role") in IN_PLACE_ROLES:  # never a row of the list: without it the form is as it was
            self._close_suggestions(None)
        # Coordinates must come from the screen as it is now: refresh a stale tree.
        if not self._last or self._acted or time.time() - self._last_ts > 1.0:
            el, acc = self._in_place(action.selector or {})
            if el is not None:
                return el, acc
            self._refresh((action.selector or {}).get("role"))
        el = None
        if action.selector:
            el = self._find(action.selector)
            role = action.selector.get("role")
            for _ in range(3):
                # Or by a part of a row that is nowhere on the screen, while the window with the row asked for opens.
                vague = el is not None and el.role == "table row" and el.bbox is None and el.name != action.selector.get("name")
                if el is None or not role or (el.role == role and not vague):
                    break
                # Found only by its name, with another role: the control asked for may not be in the tree yet (a
                # submenu that is still opening). The menu item 'Colors' is not the menu 'Colors': look again.
                time.sleep(0.3)
                self._snapshot_sync()
                el = self._find(action.selector)
        if el is None and action.element_id:
            el = next((p[0] for p in self._last if p[0].id == action.element_id), None)
        if el is None:
            # The screen may have changed since the agent's snapshot: refresh once.
            self._snapshot_sync()
            if action.selector:
                el = self._find(action.selector)
        if el is None and action.selector and action.selector.get("role") == "table cell":
            return self._cell(str(action.selector.get("name") or ""))
        if el is None and action.selector and action.selector.get("role") == "table row":
            for look in (self._unseen_cell, self._row_out_of_view):
                el, acc = look(str(action.selector.get("name") or ""))
                if el is not None:
                    break
            if el is not None:
                return el, acc
        if el is None and action.selector:
            el = self._scroll_to(action.selector)
        if el is None and action.selector and (asked := action.selector.get("window")) and self._front and asked != self._front and any(
                w == asked for w in {e.window for e, _ in self._last}) and not self._close_news(self._front):
            el = self._find(action.selector)  # what is only drawn on a window is read when it is in front
        if el is None:
            return None, None
        acc = next((p[1] for p in self._last if p[0] is el), None)
        return el, acc

    def _unseen_cell(self, name: str) -> tuple[Element | None, Any]:
        """The cell "Order 7, Invoice" of a table that has nothing chosen yet, so it does not tell that a click chooses a
        cell and its cells are not listed (_cell_elements). In a table with one row, whatever that row is called now."""
        row, _, column = name.rpartition(", ")
        for table, grid, at, path, window, shift in self.__dict__.get("_small", []) if row and column else []:
            cols = [c.lower() for c in grid["columns"]]
            if cols.count(column.lower()) != 1:
                continue
            col, named = cols.index(column.lower()), next(i for i, c in enumerate(cols) if c)
            here = [r for cells, r in zip(grid["rows"], at, strict=False) if len(at) == 1 or cells[named].lower() == row.lower()]
            if len(here) == 1 and col != named:
                return Element(id="", role="table row", name=name, actions=["click"], path=f"{path}.row{here[0]}.col{col}",
                               window=window, attrs={"first": name, "column": grid["columns"][col]}), _RowRef(table, here[0], shift, col)
        return None, None

    def _row_out_of_view(self, name: str) -> tuple[Element | None, Any]:
        """The row of a long list with this name, or with this text in exactly one row, when it is not in view."""
        want = name.strip().lower()
        for table, path, window, shift in self.__dict__.get("_long", []) if want else []:
            try:
                t = table.queryTable()
                n, by_cell = t.nRows, []
                for r in range(min(n, SEARCHED_ROWS)):
                    cells = [c for c in (_cell_text(t.getAccessibleAt(r, i)) for i in range(min(t.nColumns, 3))) if c]
                    if " ".join(cells[:ROW_NAME_CELLS]).lower() == want:
                        by_cell = [(r, cells)]
                        break
                    if any(c.lower() == want for c in cells):
                        by_cell.append((r, cells))
            except Exception:  # noqa: BLE001 - it closed
                continue
            if len(by_cell) == 1:
                r, cells = by_cell[0]
                return Element(id="", role="table row", name=" ".join(cells[:ROW_NAME_CELLS]), actions=["click"], path=f"{path}.row{r}",
                               window=window, attrs={"first": name}), _RowRef(table, r, shift)
        return None, None

    def _scroll_to(self, selector: dict[str, Any]) -> Element | None:
        """A row of a tree or a list that is not in view, found by turning the wheel over its list, as a person looks
        for it: only rows on screen are listed. Down to the end, then up to the start; at once None when the list
        does not move. OpenRocket's tree showed 10 of 13 parts, and no tool reached the last three."""
        role, name = selector.get("role"), str(selector.get("name") or "")
        if role not in SCROLLED_ROLES or not name:
            return None
        missed = self.__dict__.setdefault("_not_in_list", {})
        if time.time() - missed.get((role, name), 0.0) < 8.0:
            return None  # looked for a moment ago: the caller asks again while it waits for a screen
        front = max((p[0].window for p in self._last if p[0].role == role), key=len, default="")

        def rows() -> list[Element]:
            return [p[0] for p in self._last if p[0].role == role and p[0].bbox and p[0].window == front]
        for button in ("5", "4"):
            for _ in range(SCROLL_TURNS):
                here = rows()
                if not here:
                    break
                x, y = here[len(here) // 2].center or (0, 0)
                xdotool("mousemove", str(x), str(y))
                xdotool("click", "--repeat", "3", button)
                if (acc := next((p[1] for p in self._last if p[0] is here[0] and p[0].attrs.get("drawn")), None)) is not None:
                    _mouse_off(acc)
                time.sleep(0.15)
                self._snapshot_sync()
                if (el := self._find(selector)) is not None:
                    for _look in range(6):  # until the list stands still: a click on a moving row takes its neighbour
                        was = el.bbox
                        time.sleep(0.25)
                        self._snapshot_sync()
                        el = self._find(selector) or el
                        if el.bbox == was:
                            break
                    return el
                if [r.name for r in rows()] == [r.name for r in here]:
                    break
        if rows():  # a list that is not on the screen yet says nothing about what is in it
            missed[(role, name)] = time.time()
        return None

    def _act_sync(self, action: Action) -> ActionResult:
        if why := account_refusal(self, action):
            return ActionResult(ok=False, error=why)
        try:
            if action.kind == "key":
                self._raise_window()
                self._screen().before()
                xdotool("key", "--clearmodifiers", *(action.keys or "").split())
                self._done(0.4)
                return ActionResult(ok=True, waited=self._screen().since())
            if action.kind == "click_xy":
                xdotool("mousemove", str(action.x), str(action.y))
                time.sleep(0.12)
                self._screen().before()
                click_mouse()
                self._done(0.4)
                return ActionResult(ok=True, point=(action.x or 0, action.y or 0), waited=self._screen().since())
            if action.kind == "type" and not action.selector and not action.element_id and action.x is not None:
                xdotool("mousemove", str(action.x), str(action.y))
                click_mouse()
                time.sleep(0.15)
                if holder := self._not_a_field():
                    return ActionResult(ok=False, point=(action.x, action.y or 0), error=(
                        f"nothing was typed: there is no text field at that place, the keyboard is on {holder}, where letters are "
                        "shortcuts"))
                self._screen().before()
                xdotool("type", "--delay", "25", "--", action.text or "")
                self._done(0.35)
                return ActionResult(ok=True, point=(action.x, action.y or 0), waited=self._screen().since())
            if action.kind in ("scroll", "draw", "drag", "select"):
                self._acted = True
            if action.kind == "wait":
                time.sleep(min(float(action.text or 1), 5))
                return ActionResult(ok=True)
            if action.kind == "scroll":
                button = "5" if action.delta >= 0 else "4"
                xdotool("click", "--repeat", str(max(1, abs(action.delta) or 3)), button)
                return ActionResult(ok=True)
            if action.kind == "draw":
                return self._draw(action)
            if action.kind == "canvas_change":
                return self._canvas_change()
            if action.kind == "read_drawn":
                return self._read_drawn()
            el, acc = self._resolve(action)
            if el is None:
                return ActionResult(ok=False, error="element not found in the current screen")
            if why := account_refusal(self, action, el):
                return ActionResult(ok=False, error=why, target=el)
            if action.kind in ("click", "double_click", "focus", "select", "type", "drag"):
                el, acc = self._out_of_menu(el, acc)
                if el is None:
                    return ActionResult(ok=False, error="element not found in the current screen: it was gone once the open menu closed")
                if over := self._covered(el):
                    return ActionResult(ok=False, error=over, target=el)
            point = el.center
            if action.kind == "select" and action.text and el.role == "combo box" and _pick_option(acc, action.text):
                time.sleep(0.3)  # the app takes the option as if it was clicked (a Java combo's are labels in a list)
                return ActionResult(ok=True, target=el, point=point)
            if action.kind in ("click", "double_click", "focus", "select"):
                self._click(el, acc, double=action.kind == "double_click")
                if el.role == "table cell" and (ends := range_ends(str((action.selector or {}).get("name") or ""))):
                    (top, left), (bottom, right) = ends  # with the keyboard: its end may be out of view
                    for key, times in (("shift+Down", bottom - top), ("shift+Right", right - left)):
                        if times:
                            xdotool("key", "--clearmodifiers", "--repeat", str(times), "--delay", "15", key)
                if action.kind == "select" and action.text:
                    time.sleep(0.4)
                    self._snapshot_sync()
                    opt = self._find({"role": "menu item", "name": action.text}) or next(
                        (e for e, _ in self._last if e.role in ("table cell", "list item") and not e.window
                         and e.name.strip().lower() == action.text.strip().lower()), None)
                    if opt is None:
                        offered = [e.name for e, _ in self._last if e.role in ("table cell", "list item") and not e.window]
                        if offered:
                            xdotool("key", "--clearmodifiers", "Escape")  # closes the list again
                            return ActionResult(ok=False, target=el, point=point, error=(
                                f"option {action.text!r} not found; it offers {', '.join(map(repr, offered[:30]))}"))
                        return ActionResult(ok=False, error=f"option {action.text!r} not found", target=el, point=point)
                    oacc = next(p[1] for p in self._last if p[0] is opt)
                    self._click(opt, oacc)
                self._done(0.45)
                if el.role in OPENING_ROLES or action.kind == "double_click":
                    self._opened()
                if el.role == "menu" and action.kind == "click":
                    self._menu_opened(el)
                return ActionResult(ok=True, target=el, point=point, waited=self._screen().since(), note=_ticked(el, acc))
            if action.kind == "drag":
                if not el.bbox:
                    return ActionResult(ok=False, error="the element has no box to drag in", target=el)
                x1, y1, x2, y2 = (str(int(v)) for v in drag_points(el.bbox, action.text))
                xdotool("mousemove", x1, y1)
                xdotool("mousedown", "1")
                for i in range(1, 9):  # in steps: apps draw only while the mouse moves
                    xdotool("mousemove", str(int(int(x1) + (int(x2) - int(x1)) * i / 8)), str(int(int(y1) + (int(y2) - int(y1)) * i / 8)))
                    time.sleep(0.02)
                xdotool("mouseup", "1")
                time.sleep(0.3)
                return ActionResult(ok=True, target=el, point=point)
            if action.kind == "type" and el.attrs.get("box") == "slide":
                self._click(el, acc, double=True)
                time.sleep(0.4)
                xdotool("key", "--clearmodifiers", "ctrl+a", "BackSpace")
                for n, line in enumerate((action.text or "").split("\n")):
                    if n:
                        xdotool("key", "--clearmodifiers", "Return")
                    if line:
                        xdotool("type", "--delay", "25", "--", line)
                xdotool("key", "--clearmodifiers", "Escape", "Escape")  # out of the text, then out of the box
                self._done(0.35)
                return ActionResult(ok=True, target=el, point=point)
            if action.kind == "type":
                cell = el.role == "table cell"
                if cell and not any(el.path.startswith(path + ".") for _, path, _ in self._tables):
                    return self._type_in_row(el, acc, action.text or "", point)
                if not _has_focus(acc):  # a click would drop the selection the agent just made (ctrl+a)
                    if not self._take_focus(el, acc):
                        return ActionResult(ok=False, error=f"nothing was typed: a click on {el.name!r} did not move the keyboard "
                                                            "there from the field before", target=el, point=point)
                # Typing into a one-line field sets its value, as in a browser: the old value would join the new one
                # (1080 and 540 make 1080540; GIMP's file name 'Untitled.png' and 'test.png' make test.png.png).
                # A document or a multi-line text keeps its text, and a sheet's cell only clears when asked.
                if action.clear or (not cell and (el.role == "spin button" or _single_line(acc))):
                    # In a sheet ctrl+a selects every cell: Delete empties the one cell instead.
                    xdotool("key", "--clearmodifiers", *(["Delete"] if cell else ["ctrl+a", "BackSpace"]))
                self._screen().before()
                self._typed, self._may_suggest = (None, 0.0) if cell else (acc, time.monotonic())
                if cell:
                    # Text typed into a cell is only its value once the edit is ended: a read right after would
                    # find the cell still empty, and a formula still unworked.
                    type_in_cells(action.text or "")
                else:
                    xdotool("type", "--delay", "25", "--", action.text or "")
                self._done(0.35)
                return ActionResult(ok=True, target=el, point=point, waited=self._screen().since())
            return ActionResult(ok=False, error=f"unsupported action {action.kind}")
        except Exception as exc:  # noqa: BLE001
            return ActionResult(ok=False, error=f"{type(exc).__name__}: {exc}")

    def _type_in_row(self, el: Element, acc: Any, text: str, point: Any) -> ActionResult:
        """Writes a cell of a list with columns, which is no spreadsheet: its text can only change in the small field that a
        click opens in it, the second one where the first only selects the row. Without that field the letters went to the
        list itself: Planner searched its rows for "Example", took the space for "edit this row", and wrote "four"."""
        if not el.bbox:
            return ActionResult(ok=False, error=f"nothing was typed: {el.name!r} is not on the screen", target=el, point=point)
        found = _field_in_cell(el.bbox)
        for _ in range(2):
            if found:
                break
            self._click(el, acc)
            time.sleep(0.5)  # a second click that comes too fast is a double click: it opens the row
            found = _field_in_cell(el.bbox)
        if not found:
            return ActionResult(ok=False, error=f"nothing was typed: no field opened in this cell ({el.name!r}). Its column may only show a "
                                "value: use the cell of another column, or the window that edits the row", target=el, point=point)
        self._screen().before()
        self._typed, self._may_suggest = None, 0.0
        # not ctrl+a: an app may have that key for all of its rows, and the text then went into the middle of the old one
        xdotool("key", "--clearmodifiers", "Home", "shift+End", "BackSpace")
        xdotool("type", "--delay", "25", "--", text)
        xdotool("key", "--clearmodifiers", "Return")
        self._done(0.35)
        return ActionResult(ok=True, target=el, point=point, waited=self._screen().since())

    def _menu_opened(self, menu: Element, timeout: float = 1.5) -> None:
        """A menu's items show a moment after the click (a submenu slides open): wait until items other than the
        ones shown before are on the screen, so the next look sees the menu that opened, not the one before."""
        before = {e.name for e, _ in self._last if e.role == "menu item"}
        end = time.time() + timeout
        while time.time() < end:
            self._snapshot_sync()
            shown = {e.name for e, _ in self._last if e.role == "menu item"}
            if shown - before:
                return
            time.sleep(0.15)

    def _draw(self, action: Action) -> ActionResult:
        """Strokes on an image editor's canvas, at points in the image's own pixels. Where the image is on the
        screen (its zoom and scroll) is measured, not guessed: the pointer is moved to two points of the canvas and
        the app's own readout of where it is (GIMP's status bar: '246, 242') says which pixels those are."""
        strokes = draw_strokes(action.text)
        if not strokes:
            return ActionResult(ok=False, error="no points to draw: give them as 'x,y x,y', strokes split by ';'")
        mode = action.mode or "drag"
        if mode not in DRAW_MODES:
            return ActionResult(ok=False, error=f"unknown draw mode {mode!r}: drag or clicks")
        self._raise_window()
        canvas, readout = self._canvas()
        if canvas is None:
            return ActionResult(ok=False, error="no image canvas with a pointer position readout on the screen: "
                                                "open or create an image first")
        to_screen = self._calibrate(canvas, readout)
        if to_screen is None:
            return ActionResult(ok=False, error="could not tell where the image is on the screen")
        cx, cy, cw, ch = canvas
        screen = [[to_screen(p) for p in st] for st in strokes]
        try:
            before = grab_box(canvas)
        except Exception:  # noqa: BLE001 - only for the note
            before = None
        for st, pts in zip(strokes, screen):
            for (ix, iy), (sx, sy) in zip(st, pts):
                if not (cx <= sx < cx + cw and cy <= sy < cy + ch):
                    return ActionResult(ok=False, error=f"point {ix:g},{iy:g} is outside the part of the image shown on "
                                                        "the screen: zoom out or fit the image in the window first")
        for pts in screen:
            if mode == "clicks":
                for sx, sy in pts:
                    xdotool("mousemove", str(round(sx)), str(round(sy)), "click", "1")
                    time.sleep(0.08)
                continue
            x0, y0 = pts[0]
            xdotool("mousemove", str(round(x0)), str(round(y0)))
            time.sleep(0.05)
            chain = ["mousedown", "1"]
            if len(pts) == 1:  # a dab: the app paints only once the pointer moves
                pts = [pts[0], (x0 + 1, y0), pts[0]]
            for (ax, ay), (bx, by) in zip(pts, pts[1:]):
                # Several moves even for a short drag: an app takes one move as a click (GIMP selects nothing).
                n = max(4, int(max(abs(bx - ax), abs(by - ay)) / 6))
                for i in range(1, n + 1):
                    chain += ["mousemove", str(round(ax + (bx - ax) * i / n)), str(round(ay + (by - ay) * i / n)),
                              "sleep", "0.004"]
            _run(["xdotool", *chain, "sleep", "0.03", "mouseup", "1"], timeout=120)
            time.sleep(0.06)
        time.sleep(0.3)
        self._drawn = (canvas, before, to_screen) if before is not None else None
        res = self._canvas_change()
        return ActionResult(ok=True, point=(round(screen[-1][-1][0]), round(screen[-1][-1][1])), note=res.note)

    def _read_drawn(self) -> ActionResult:
        """The text of the window in front that is only drawn: a page of a PDF, a count in a panel the tree leaves out."""
        for _ in range(4):
            self._snapshot_sync()
            front, box = _front_window()
            if (advert := self._advert()) and not self._close_news(advert):
                continue
            if box:
                break
            time.sleep(0.4)  # a menu of a Java app that is still closing has the screen
        if box is None:  # no window has the keyboard: the screen holds nothing but this app
            front, box = self._front, (0, 0, *_screen_size())
        image = _grab(*box) or _grab(*(box := (0, 0, *_screen_size())))  # a window half off the screen gives no picture
        if image is None or shutil.which("tesseract") is None:
            return ActionResult(ok=False, error="the screen could not be read: that takes tesseract and xwininfo")
        shown = [e for e, _ in self._last if e.window in (front, "")]
        w, h = _screen_size()
        # What stands on a control is its name, or an icon read as letters.
        covers = [e.bbox for e in shown if e.bbox and e.bbox[3] <= 60]
        if strip := drawn_labels.strip(box, [b for e in shown if (b := e.bbox) and not e.attrs.get("seen")]):
            covers.append(strip)
        lines = drawn_labels.read_lines(image.crop((0, 0, min(box[2], w - box[0]), min(box[3], h - box[1]))),
                                        [t for e in shown for t in (e.name, e.value) if t] + self._texts,
                                        [(x - box[0], y - box[1], bw, bh) for x, y, bw, bh in covers])
        return ActionResult(ok=True, note="\n".join(lines))

    def _canvas_change(self) -> ActionResult:
        """How much of the canvas looks different from just before the last draw. A tool that fills a selection
        it drew asks again once the fill is done: right after the clicks only the selection's outline shows."""
        drawn = getattr(self, "_drawn", None)
        if drawn is None:
            return ActionResult(ok=True)
        canvas, before, to_screen = drawn
        try:
            after = grab_box(canvas)
            share = changed_share(before, after)
            words = canvas_words(before, after, canvas, to_screen)
        except Exception:  # noqa: BLE001 - only for the note
            return ActionResult(ok=True)
        head = f"the canvas changed: {share * 100:.1f}% of it" if share >= 0.0005 else \
            "the canvas changed: less than 0.1% of it" if words.startswith(", from") else "the canvas did not change"
        return ActionResult(ok=True, note=f"{head}{words}")

    def _canvas(self) -> tuple[tuple[int, int, int, int] | None, Any]:
        """The box of the canvas in the front window, and the label that reads where the pointer is in the image.
        The readout is empty while the pointer is off the canvas: the pointer is first moved over the largest panes
        until one of them makes it show. An open menu holds the pointer, and a stroke would only close it: when the
        readout still does not show, the menus are closed (Escape) and the panes hovered again."""
        canvas, readout, panes = self._find_canvas()
        for attempt in range(2):
            for box in sorted(panes, key=lambda b: -b[2] * b[3])[:3]:
                if readout is not None:
                    return canvas, readout
                xdotool("mousemove", str(box[0] + box[2] // 2), str(box[1] + box[3] // 2))
                time.sleep(0.25)
                canvas, readout, _ = self._find_canvas()
            if readout is not None or attempt:
                break
            for _ in range(3):
                xdotool("key", "Escape")
                time.sleep(0.15)
            canvas, readout, panes = self._find_canvas()
        return canvas, readout

    def _find_canvas(self) -> tuple[tuple[int, int, int, int] | None, Any, list[tuple[int, int, int, int]]]:
        import pyatspi

        frames = self._frames()
        panes: list[tuple[int, int, int, int]] = []
        # The front window first; a canvas behind a toolbox or a dock that has the focus is found too.
        front = [f for f in frames if _active(f)]
        for frame in front + [f for f in frames if f not in front]:
            readout, boxes = None, []
            stack = [(frame, 0)]
            seen = 0
            while stack and seen < MAX_NODES:
                acc, depth = stack.pop()
                seen += 1
                try:
                    role = acc.getRoleName()
                    if depth and not acc.getState().contains(pyatspi.STATE_SHOWING):
                        continue
                    ext = acc.queryComponent().getExtents(pyatspi.DESKTOP_COORDS)
                    box = (int(ext.x), int(ext.y), int(ext.width), int(ext.height))
                    if role == "label" and readout is None and COORD_RX.match(acc.name or ""):
                        readout = (acc, box)
                    elif role in CANVAS_ROLES and box[2] > 50 and box[3] > 50:
                        boxes.append(box)
                    n = acc.childCount
                except Exception:  # noqa: BLE001 - a window that changed while it was read
                    continue
                if depth < MAX_DEPTH:
                    for i in reversed(range(min(n, 200))):
                        try:
                            stack.append((acc.getChildAtIndex(i), depth + 1))
                        except Exception:  # noqa: BLE001
                            continue
            if readout is None:
                panes += boxes
                continue
            rx, ry = readout[1][0], readout[1][1]
            # The canvas is the largest pane that does not hold the readout too (the window around both does).
            inside = [b for b in boxes if not (b[0] <= rx < b[0] + b[2] and b[1] <= ry < b[1] + b[3])]
            if inside:
                return max(inside, key=lambda b: b[2] * b[3]), readout[0], panes
        return None, None, panes

    def _calibrate(self, canvas: tuple[int, int, int, int], readout: Any):  # noqa: ANN202
        """screen = f(image pixel), from the readout at three points of the canvas."""
        x, y, w, h = canvas

        def read_at(sx: int, sy: int) -> tuple[float, float] | None:
            xdotool("mousemove", str(sx + 3), str(sy + 3))
            time.sleep(0.05)
            xdotool("mousemove", str(sx), str(sy))
            last = None
            for _ in range(20):
                time.sleep(0.05)
                try:
                    m = COORD_RX.match(readout.name or "")
                except Exception:  # noqa: BLE001
                    return None
                val = (float(m.group(1)), float(m.group(2))) if m else None
                if val is not None and val == last:
                    return val
                last = val
            return last

        a = (x + w * 3 // 10, y + h * 3 // 10)
        b = (x + w * 7 // 10, y + h * 7 // 10)
        c = (x + w * 7 // 10, y + h * 3 // 10)
        ia, ib, ic = read_at(*a), read_at(*b), read_at(*c)
        if not (ia and ib and ic) or ib[0] == ia[0] or ib[1] == ia[1]:
            return None
        kx, ky = (ib[0] - ia[0]) / (b[0] - a[0]), (ib[1] - ia[1]) / (b[1] - a[1])
        # The third point checks the two: a readout that lags behind the pointer gives a map that misses it.
        if abs(ia[0] + kx * (c[0] - a[0]) - ic[0]) > 2 + abs(kx) or abs(ia[1] - ic[1]) > 2 + abs(ky):
            return None

        def to_screen(p: tuple[float, float]) -> tuple[float, float]:
            # The readout names the pixel the pointer is in (at a, the pixel ia).
            return a[0] + (p[0] - ia[0]) / kx, a[1] + (p[1] - ia[1]) / ky

        return to_screen

    def _close_suggestions(self, target: tuple[int, int] | None) -> None:
        """The list of suggestions that opens under a field while it is typed in takes the next click for itself: it only
        closes, and what is typed then goes into the field before (HomeBank: the category became the payee). So it is closed
        first, unless the click is meant for a row of it."""
        typed_at = self.__dict__.get("_may_suggest")
        if not typed_at:
            return
        self._may_suggest = 0.0
        time.sleep(max(0.0, typed_at + SUGGESTS_S - time.monotonic()))
        shown = _Popups(_window_classes(self.app), _Popups.LIST_TYPES)
        if shown.rects() and not (target and shown.contain(*target)):
            # A list with nothing to suggest closes by itself (a new file's name): the Escape would then close the form.
            stays = time.monotonic() + SUGGESTS_NOTHING_S
            while time.monotonic() < stays:
                time.sleep(0.03)
                if not _Popups(shown.wm_class, shown.types).rects():
                    return
            xdotool("key", "--clearmodifiers", "Escape")
            until = time.monotonic() + 0.5
            while time.monotonic() < until and _Popups(shown.wm_class, shown.types).rects():
                time.sleep(0.02)

    def _not_a_field(self) -> str:
        """The control that has the keyboard when it is one that takes no text, else "". A field that was only seen on the
        screenshot may not be there: the letters typed at Bygfoot's "search field" opened its transfer list."""
        self._snapshot_sync()
        held = [(e, a) for e, a in self._last if _has_focus(a)]
        if len(held) != 1 or held[0][0].role not in NO_TEXT_ROLES:
            return ""
        return held[0][0].label()

    def _out_of_menu(self, el: Element, acc: Any) -> tuple[Element | None, Any]:
        """The control to act on, with every open menu it is not in closed. While a menu is open the toolkit takes a click
        anywhere else as "close the menu" and nothing more: the tab a learner clicked in Bygfoot never came forward, and it
        noted that clicks on the rows of that tab do nothing."""
        if el.role in MENU_ITEM_ROLES:
            return el, acc
        for _ in range(4):
            shown = [(e, a) for e, a in self._last if e.role in MENU_ITEM_ROLES and e.path]
            covers = [(e, a) for e, a in shown if (top := _menu_top(e.path, a)) is not None and not (
                el.path == top or el.path.startswith(top + "."))]
            names = {(e.path, e.name) for e, _ in covers}
            if not names or names == self.__dict__.get("_fixed_items"):
                return el, acc
            xdotool("key", "--clearmodifiers", "Escape")
            time.sleep(0.25)
            self._snapshot_sync()
            same = [(e, a) for e, a in self._last if e.role == el.role and e.name == el.name]
            found = next(((e, a) for e, a in same if e.path == el.path), same[0] if len(same) == 1 else None)
            if found is None:
                return None, None
            el, acc = found
            if names <= {(e.path, e.name) for e, _ in self._last}:  # entries that are always there: no menu to close
                self._fixed_items = names
        return el, acc

    def _covered(self, el: Element) -> str:
        """What to say when another window of the app lies over the control, "" when the way is free. The click would land on
        that window: PDF Studio Viewer's news came up over its toolbar, and a click on "Close" opened the advertisement. News
        with nothing to decide is closed first, as a person does; anything else is for the caller to answer."""
        for _ in range(in_the_way.MAX_POPUPS):
            if not (el.center and el.window and self._front and el.window != self._front):
                return ""
            self._bring_forward(el.window)
            front, box = _front_window()
            if not box or front == el.window or not any(e.window == front for e, _ in self._last):
                return ""
            if why := self._close_news(front):  # beside the control it still holds the keyboard
                over = box[0] <= el.center[0] < box[0] + box[2] and box[1] <= el.center[1] < box[1] + box[3]
                return why if over else ""
        return ""

    def _close_news(self, window: str) -> str:
        """Closes a window that only tells something; else why it is left alone."""
        its = [(e, a) for e, a in self._last if e.window == window]
        buttons = [(e, a) for e, a in its if e.role == "push button" and e.name]
        popup = {"buttons": [e.name for e, _ in buttons], "text": window,
                 "form": any(e.role in ("combo box", "spin button") or (e.role in ("text", "entry") and "editable" in e.states) for e, _ in its)}
        pick, why = in_the_way.way_out(popup)
        if pick is None:
            return in_the_way.left_alone(popup, why)
        self._click(*buttons[pick])
        time.sleep(0.4)
        self._snapshot_sync()
        return in_the_way.left_alone(popup) if any(e.window == window for e, _ in self._last) else ""

    def _take_focus(self, el: Element, acc: Any) -> bool:
        """Clicks a field and waits until it has the keyboard. False when the field typed in before keeps it: the text would
        go there. An app that does not say which control has the keyboard is believed."""
        before = self.__dict__.get("_typed")
        for wait in (0.15, 0.5):
            self._click(el, acc)
            until = time.monotonic() + wait
            while time.monotonic() < until:
                if _focus_within(acc):
                    return True
                time.sleep(0.01)
            if before is None or not _has_focus(before):
                return True
        return False

    def _bring_forward(self, title: str) -> None:
        """The window a control is in, in front of the app's other windows. A question the app did not tie to its main
        window is covered as soon as the main window is clicked, and a click on its button lands on what covers it."""
        if title and self._front and title != self._front:
            self._to_front(title)

    def _show_question(self, frames: list[Any]) -> None:
        """A question that blocks the app (a modal window), when another window of the app covers it: comes forward, since
        that other window takes no click until it is answered. Bygfoot's weekly news covers its warnings."""
        import pyatspi

        def has(frame: Any, state: Any) -> bool:
            try:
                return bool(frame.getState().contains(state))
            except Exception:  # noqa: BLE001 - it closed
                return False
        modal = getattr(pyatspi, "STATE_MODAL", None)
        front = [f for f in frames if _active(f)]
        if modal is None or len(front) != 1 or has(front[0], modal):
            return
        waiting = [f for f in frames if has(f, modal) and has(f, pyatspi.STATE_SHOWING)]
        if waiting and (title := getattr(waiting[-1], "name", "")):
            self._to_front(title)

    def _to_front(self, title: str) -> None:
        wm_class = self.app.get("wm_class") or self.app.get("process")
        if not wm_class:
            return
        with contextlib.suppress(Exception):  # no such window for the window manager: the click goes where it is
            ids = xdotool("search", "--onlyvisible", "--class", wm_class).split()
            its = [i for i in ids if xdotool("getwindowname", i).strip() == title]
            if its and xdotool("getactivewindow") not in its:
                # Not --sync: a window behind one that waits for an answer never comes forward, and that waited 10 s for it.
                xdotool("windowactivate", its[-1])
                until = time.monotonic() + 0.6
                while time.monotonic() < until and xdotool("getactivewindow") not in its:
                    time.sleep(0.03)
                time.sleep(0.1)

    def _click(self, el: Element, acc: Any, double: bool = False) -> None:
        center = el.center
        self._bring_forward(el.window)
        self._close_suggestions(center)
        if isinstance(acc, _RowRef):
            box = acc.box()
            if box is None:  # out of view: selected, which scrolls it into view, then clicked where it is
                acc.select()
                time.sleep(0.3)
                box = acc.box()
            if box is None:
                acc.wheel()
                box = acc.box()
            if box is None:
                if double:  # selected at most, and nothing opened: not a double click that worked
                    raise RuntimeError(f"the row {el.name!r} has no place on the screen to double click")
                return
            center = (box[0] + box[2] // 2, box[1] + box[3] // 2)
            xdotool("mousemove", str(center[0]), str(center[1]))
            time.sleep(HOVER_S)
            self._screen().before()
            click_mouse(double)
            return
        if (self._click_mode == "mouse" or el.attrs.get("drawn") or acc is None) and center is not None:
            xdotool("mousemove", str(center[0]), str(center[1]))
            time.sleep(HOVER_S)
            self._screen().before()
            click_mouse(double)
            if el.attrs.get("drawn"):
                time.sleep(0.1)
                _mouse_off(acc)
            return
        self._screen().before()
        try:
            ai = acc.queryAction()
            for i in range(ai.nActions):
                if ai.getName(i).lower() in CLICK_ACTION_NAMES:
                    ai.doAction(i)
                    return
            if ai.nActions:
                ai.doAction(0)
                return
        except Exception:  # noqa: BLE001
            pass
        if center is not None:
            xdotool("mousemove", str(center[0]), str(center[1]))
            click_mouse()

    async def screenshot(self) -> bytes:
        return await self._call(take_screenshot_png)


FILE_CHOOSER = "file chooser"  # the role of GTK's window to choose a file or a folder
PATH_BOX = "Location"  # its box for a path, as GTK 2 calls it
DOCUMENT_ROLE = "document text"
SLIDE_ROLE = "document presentation"
SUGGESTS_NOTHING_S = 0.4  # how long a list of suggestions that has none is shown before it closes: 0.3 s in GTK's file dialog
SUGGESTS_S = 0.25  # from the last key to the list of suggestions: GTK waits 0.1 s before it opens it
HOVER_S = 0.05  # the mouse over a control before the click: a toolkit presses only what it saw the mouse enter
OPENING_ROLES = ("push button", "menu item", "toggle button", "icon", "link")  # a click on them may open a window
# Controls that stay where they are while a form is filled (see _in_place).
IN_PLACE_ROLES = ("spin button", "text", "entry", "password text", "push button", "check box", "radio button", "toggle button")
SCROLLED_ROLES = ("tree item", "list item")
SCROLL_TURNS = 14  # of the wheel, three notches each, one way


def _check_group(path: str, menu_paths: set[str]) -> tuple[int, str]:
    """The window (its index) and the innermost open menu an element is in ("" for none), from its path."""
    parts = path.split(".")
    for i in range(len(parts) - 1, 0, -1):
        prefix = ".".join(parts[:i])
        if prefix in menu_paths:
            return int(parts[0]), prefix
    return int(parts[0]), ""


CHECK_CACHE_MAX = 256
CHECK_TRIES = 3  # a window whose names cannot be found on the screen is looked at this many times, then left as is
CHECK_RETRY_S = 5.0
SHIFT_RECHECK_S = 30.0
SECOND_LOOK_S = 0.3


NO_TEXT_ROLES = ("push button", "toggle button", "check box", "radio button", "page tab", "menu", "table row", "slider")
MENU_ITEM_ROLES = ("menu item", "check menu item", "radio menu item")


def _tells_no_rows(acc: Any) -> bool:
    """Whether a list on screen says nothing of its rows: it has none, or its first ones have no name at all."""
    try:
        rows = [acc.getChildAtIndex(i) for i in range(min(acc.childCount, 4))]
        return all(r is not None and not (r.name or "").strip() and not _tooltip_title(r) and not r.childCount
                   or r is not None and r.getRoleName() == "unknown" and not (r.name or "").strip() for r in rows)
    except Exception:  # noqa: BLE001 - it closed while it was read
        return False


def _mouse_off(acc: Any) -> None:
    """The mouse off a list, to its corner: the balloon an app shows under a resting mouse covers the captions that the
    next read needs."""
    if box := _visible_box(acc, (1 << 15, 1 << 15)):
        xdotool("mousemove", str(max(0, box[0] - 1)), str(max(0, box[1] - 1)))


def _visible_box(acc: Any, screen: tuple[int, int]) -> tuple[int, int, int, int] | None:
    """The part of a control that is on screen: a list in a scroll pane reports the height of all its rows."""
    box = _extents(acc)
    if box is None:
        return None
    x0, y0, x1, y1 = box[0], box[1], box[0] + box[2], box[1] + box[3]
    parent = acc
    for _ in range(4):
        parent = getattr(parent, "parent", None)
        if parent is None or parent.getRoleName() in ("frame", "dialog", "window"):
            break
        around = _extents(parent)
        if around is not None and around[2] > 0 and around[3] > 0:
            x0, y0 = max(x0, around[0]), max(y0, around[1])
            x1, y1 = min(x1, around[0] + around[2]), min(y1, around[1] + around[3])
    x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, screen[0]), min(y1, screen[1])
    return (x0, y0, x1 - x0, y1 - y0) if x1 > x0 and y1 > y0 else None


class _Screen:
    """The whole screen as bytes, to tell whether it changed. The mouse pointer is not in it."""

    def __init__(self) -> None:
        self._sct: Any = None

    def picture(self) -> bytes | None:
        try:
            if self._sct is None:
                import mss

                self._sct = mss.mss()
            return bytes(self._sct.grab(self._sct.monitors[0]).bgra)
        except Exception:  # noqa: BLE001 - no display to grab
            self._sct = None
            return None


def _grab(x: int, y: int, width: int, height: int) -> Any:
    """A picture of this part of the screen (PIL), None when there is no screen to grab."""
    try:
        import mss
        from PIL import Image

        with mss.mss() as sct:
            raw = sct.grab({"left": x, "top": y, "width": width, "height": height})
            return Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
    except Exception:  # noqa: BLE001
        return None


def _screen_words() -> list[position_check.Word] | None:
    """The words on the screen now, for the position check; None when there is no screenshot or no tesseract."""
    if shutil.which("tesseract") is None:
        return None
    try:
        import mss
        from PIL import Image

        with mss.mss() as sct:
            mon = sct.monitors[0]
            raw = sct.grab(mon)
            img = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
            origin = (int(mon.get("left", 0)), int(mon.get("top", 0)))
    except Exception:  # noqa: BLE001 - no display to grab: no check
        return None
    words = position_check.ocr_words(img)
    if words is None or origin == (0, 0):
        return words
    return [position_check.Word(w.text, (w.box[0] + origin[0], w.box[1] + origin[1], w.box[2], w.box[3])) for w in words]
# An image editor's canvas and its readout of where the pointer is, in the image's pixels ("246, 242" in GIMP).
CANVAS_ROLES = {"drawing area", "canvas", "panel"}
COORD_RX = re.compile(r"^\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*$")


# Java apps (Swing, AWT) reach the bus through the Java ATK wrapper (toolkit "J2SE-access-bridge"), which gets
# positions wrong in two ways a click must undo:
# - A window placed by the window manager after Java showed it keeps reporting its controls where Java put it
#   (0,0 of the screen) until it is moved: the window's real place is read from X (_x_shift).
# - The items of a menu are reported from the menu's own place (File in the menu bar), not from the popup window
#   they are drawn in: every item reads one menu bar height too high, and a click lands on the item above. The popup
#   menu itself reports its real place, so each item is moved by the popup's offset (_menu_shift).
JAVA_TOOLKITS = ("j2se", "java")
OLD_JAVA = "-Djava.security.manager=allow"
FRAME_SHIFT_TTL = 3.0
_ERE_SPECIAL = re.compile(r"([.^$*+?()\[\]{}|\\])")


def toolkit_name(acc: Any) -> str:
    """The toolkit of the app an accessible belongs to, as AT-SPI names it (GTK, Qt, J2SE-access-bridge), or ""."""
    try:
        return str(acc.getApplication().get_toolkit_name() or "")
    except Exception:  # noqa: BLE001
        return ""


def _plain_button(acc: Any, name: str, state_set: Any) -> str:
    """The caption of a button that a web page inside a desktop app (Electron) made of a plain box, or "". The app tells
    neither its role nor that it can be clicked: Typora's "Replace" and "All" are texts like the ones of the document. What
    tells them apart is the shape: a small box with room around one short text or picture, outside what can be edited."""
    import pyatspi

    try:
        if state_set.contains(pyatspi.STATE_EDITABLE) or acc.childCount != 1:
            return ""
        inside = acc.getChildAtIndex(0)
        role = inside.getRoleName()
        box, held = _extents(acc), _extents(inside)
        if not box or not held or not 18 <= box[3] <= 44 or not 18 <= box[2] <= 160:
            return ""
        if role in ("image", "icon"):  # a picture says nothing: the box has to have a name of its own
            return name if name and box[2] <= 48 else ""
        caption = (inside.name or "").strip()
    except Exception:  # noqa: BLE001 - it went while it was read
        return ""
    if role != "static" or not 2 <= len(caption) <= 24 or not any(c.isalpha() and not "\ue000" <= c <= "\uf8ff" for c in caption):
        return ""
    return caption if box[2] - held[2] >= 12 and box[3] - held[3] >= 6 else ""


def _is_java(acc: Any, kit: str | None = None) -> bool:
    kit = (toolkit_name(acc) if kit is None else kit).lower()
    return any(k in kit for k in JAVA_TOOLKITS)


def _extents(acc: Any) -> tuple[int, int, int, int] | None:
    import pyatspi

    try:
        e = acc.queryComponent().getExtents(pyatspi.DESKTOP_COORDS)
    except Exception:  # noqa: BLE001
        return None
    return int(e.x), int(e.y), int(e.width), int(e.height)


def _x_shift(frame: Any, title: str) -> tuple[int, int]:
    """How far a Java window really is from where it reports its controls: the X window with its title and size,
    against its root pane (the window's content, which Java reports at the window's place)."""
    try:
        pane = frame.getChildAtIndex(0)
    except Exception:  # noqa: BLE001
        return 0, 0
    box = _extents(pane) if pane is not None else None
    if not box or box[2] <= 0 or box[3] <= 0 or not title or shutil.which("xwininfo") is None:
        return 0, 0
    try:
        ids = xdotool("search", "--onlyvisible", "--name", "^" + _ERE_SPECIAL.sub(r"\\\1", title) + "$").split()
        for wid in ids[:10]:
            origin = _client_origin(_run(["xwininfo", "-id", wid]).stdout, box[2], box[3])
            if origin is not None:
                return origin[0] - box[0], origin[1] - box[1]
    except Exception:  # noqa: BLE001 - no X tools: the positions stay as reported
        pass
    return 0, 0


def _client_origin(xwininfo: str, width: int, height: int) -> tuple[int, int] | None:
    """Where on the screen a window of this size is, from `xwininfo -id`; None for a window of another size."""
    nums = {k: re.search(rf"{k}:\s+(-?\d+)", xwininfo) for k in ("Absolute upper-left X", "Absolute upper-left Y",
                                                                   "Width", "Height")}
    if not all(nums.values()):
        return None
    x, y, w, h = (int(m.group(1)) for m in nums.values())  # type: ignore[union-attr]
    return (x, y) if (w, h) == (width, height) else None


def _java_popups(frame: Any) -> list[tuple[str, int, int, int]]:
    """The popup menus of the frame's app open on the screen: (first item's name, number of items, x, y), x and y
    where that first item is on the screen. The popup's own window tells where it is: what Java says is right in one
    start of an app and off by the place of its main window in the next, so 'New' was pressed for 'Open recent'."""
    import pyatspi

    found: list[tuple[str, int, int, int]] = []
    try:
        app = frame.getApplication()
        wins = [app.getChildAtIndex(i) for i in range(min(app.childCount, 30))]
    except Exception:  # noqa: BLE001
        return found
    for win in wins:
        try:
            if win is None or win.getRoleName() != "window":
                continue
        except Exception:  # noqa: BLE001
            continue
        stack = [(win, 0)]
        while stack:
            acc, depth = stack.pop()
            try:
                if acc.getRoleName() == "popup menu":
                    if acc.getState().contains(pyatspi.STATE_SHOWING) and acc.childCount:
                        box, first = _extents(acc), acc.getChildAtIndex(0)
                        item = _extents(first)
                        if box and item and box[2] > 0:
                            x, y = _x_popup(box) or box[:2]
                            found.append(((first.name or ""), acc.childCount, x + item[0] - box[0], y + item[1] - box[1]))
                    continue
                if depth < 6:
                    stack += [(acc.getChildAtIndex(i), depth + 1) for i in range(min(acc.childCount, 10))]
            except Exception:  # noqa: BLE001
                continue
    return found


_X_CHILD = re.compile(r"^\s+(0x[0-9a-f]+) .*\s(\d+)x(\d+)\+-?\d+\+-?\d+\s+\+(-?\d+)\+(-?\d+)\s*$", re.M)


def _x_popup(box: tuple[int, int, int, int]) -> tuple[int, int] | None:
    """Where the window of a popup menu of this size is: a menu's window is a child of the root window, without a
    frame. None when none has its size (a menu drawn inside the app's window) or there are no X tools."""
    if shutil.which("xwininfo") is None:
        return None
    try:
        same = [(m[1], int(m[4]), int(m[5])) for m in _X_CHILD.finditer(_run(["xwininfo", "-root", "-children"]).stdout)
                if abs(int(m[2]) - box[2]) <= 2 and abs(int(m[3]) - box[3]) <= 2]
        for wid, x, y in same[:6]:
            if "IsViewable" in _run(["xwininfo", "-id", wid]).stdout:
                return x, y
    except Exception:  # noqa: BLE001 - no X tools: the place Java reports
        pass
    return None


def _items_key(menu: Any) -> tuple[str, int]:
    """A menu and the popup menu that shows it have the same items: their first item's name and their number."""
    try:
        return (menu.getChildAtIndex(0).name or "") if menu.childCount else "", menu.childCount
    except Exception:  # noqa: BLE001
        return "", 0


POPUP_LOOKS = 5
POPUP_LOOK_S = 0.12


def _java_open_menus(frames: list[Any], frame: Any) -> dict[tuple[str, int], tuple[int, int]]:
    """_java_menu_shifts once the popup of every open menu is there. A menu shows its items a moment before the
    popup window that draws them reports its place: until then each item is reported a few rows off, and a click on
    'Open recent' pressed 'New' (OpenRocket). A menu drawn without a window of its own is not waited for long."""
    shifts: dict[tuple[str, int], tuple[int, int]] = {}
    for look in range(POPUP_LOOKS):
        waiting: set[tuple[str, int]] = set()
        shifts = _java_menu_shifts(frames, _java_popups(frame), waiting)
        if not waiting:
            break
        if look < POPUP_LOOKS - 1:
            time.sleep(POPUP_LOOK_S)
    return shifts


def _java_menu_shifts(frames: list[Any], popups: list[tuple[str, int, int, int]],
                      waiting: set[tuple[str, int]] | None = None) -> dict[tuple[str, int], tuple[int, int]]:
    """For each open menu of a Java app (by _items_key), what to add to the positions of its items. They are
    reported next to the menu bar and drawn in the popup menu that has the same items (_java_popups). Read from the menu bars down, so a submenu (Open example) follows its menu (File). An item that
    is reached through its popup window gets the same shift. `waiting` gets the menus that show items and have no
    popup yet."""
    import pyatspi

    shifts: dict[tuple[str, int], tuple[int, int]] = {}
    places = {(p[0], p[1]): (p[2], p[3]) for p in popups}
    if not places and waiting is None:
        return shifts
    for frame in frames:
        bars, stack = [], [(frame, 0)]
        while stack:  # the menu bar is a few levels down (root pane, layered pane)
            acc, depth = stack.pop()
            try:
                if acc.getRoleName() == "menu bar":
                    bars.append(acc)
                    continue
                if depth < 4:
                    stack += [(acc.getChildAtIndex(i), depth + 1) for i in range(min(acc.childCount, 12))]
            except Exception:  # noqa: BLE001
                continue
        if not bars:
            continue
        todo = [bar.getChildAtIndex(i) for bar in bars for i in range(min(bar.childCount, 30))]
        while todo:
            menu = todo.pop()
            try:
                if menu is None or menu.getRoleName() != "menu":
                    continue
            except Exception:  # noqa: BLE001
                continue
            key = _items_key(menu)
            place, box = places.get(key), _extents(menu.getChildAtIndex(0)) if key[1] else None
            if place is None and waiting is not None and key[1]:
                try:
                    if menu.getChildAtIndex(0).getState().contains(pyatspi.STATE_SHOWING):
                        waiting.add(key)
                except Exception:  # noqa: BLE001
                    pass
            if place is None or not box or key in shifts:
                continue
            shifts[key] = place[0] - box[0], place[1] - box[1]
            try:
                todo += [menu.getChildAtIndex(i) for i in range(min(menu.childCount, 60))]
            except Exception:  # noqa: BLE001
                continue
    return shifts


FORM_FIELD_ROLES = ("spin button", "text", "entry")


def _plain(text: str) -> str:
    """The first line of a tooltip as text: '<html>The drag coefficient ...<br>A larger ...' without its tags."""
    first = re.split(r"<br\s*/?>|\n", text, maxsplit=1, flags=re.IGNORECASE)[0]
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", first)).split())[:80]


def _is_tooltip(name: str) -> bool:
    """Whether a field's name is its tooltip: a Java field without a name gives that, a sentence or a page of HTML
    ("The number of fins in the fin set."), while the label in front of it says "Number of fins:"."""
    return "<html>" in name.lower() or (name.endswith(".") and name.count(" ") >= 2) or len(name) > 60


UNIT_RX = re.compile(r"^[^\s:]{1,6}$|^[a-zA-Z\u00b0\u00b5%][^\s:]{0,5}(\s?/\s?[^\s:]{1,5})?$")


JAVA_BRIDGE = Path("/usr/share/java/java-atk-wrapper.jar")  # of libatk-wrapper-java, Debian's and Ubuntu's


def _java_options(home: str = "") -> str:
    """What a Java app is started with (another app ignores it). The accessibility bridge of Java crashes the app
    when the garbage collector frees a control it is about to announce (g_type_check_instance in libatk-bridge):
    the more room new objects have, the rarer that is. OpenRocket died every few forms with the default, and once
    in 15 collections with 1.5 GB.

    Java loads that bridge only when told to, and without it a Java app never appears on the accessibility bus. It
    also takes the user's home from the system, not from $HOME, so two private desktops would share their settings."""
    try:
        ram = os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES") // 2**20
    except (ValueError, OSError):  # pragma: no cover - not on Linux
        ram = 4096
    young = max(128, min(3072, ram // 5))
    options = f"-XX:+UseSerialGC -Xmn{young}m -Xmx{young + max(young // 3, 128)}m"
    if JAVA_BRIDGE.is_file():
        options += (f" -Xbootclasspath/a:{JAVA_BRIDGE}"
                    " -Djavax.accessibility.assistive_technologies=org.GNOME.Accessibility.AtkWrapper")
    if home and not re.search(r"[\s\"']", home):
        options += f" -Duser.home={home}"
    return options


def _unit_after(acc: Any) -> str:
    """The unit a number field is in: the short label drawn right after it ("10" [cm]). "" when none follows."""
    try:
        parent, at = acc.parent, int(acc.getIndexInParent())
        after = parent.getChildAtIndex(at + 1) if parent is not None and at + 1 < parent.childCount else None
        name = (after.name or "").strip("\u200b \t") if after is not None and after.getRoleName() == "label" else ""
    except Exception:  # noqa: BLE001 - not in a form, or the window changed
        return ""
    return name if name and not name.isdigit() and UNIT_RX.match(name) else ""


def _label_before(acc: Any) -> str:
    """A Java form's field has no label relation: its label ("Length:") is the control drawn just before it in the
    same panel. A spin button's text box takes its spin button's label."""
    try:
        parent = acc.parent
        up, hops = parent, 0
        while up is not None and hops < 3 and up.getRoleName() in ("panel", "filler", "spin button"):
            if up.getRoleName() == "spin button":  # its text box sits in an editor panel inside it
                acc, parent = up, up.parent
                break
            up, hops = up.parent, hops + 1
        if parent is None:
            return ""
        siblings = [parent.getChildAtIndex(i) for i in range(min(parent.childCount, 200))]
        try:
            at = int(acc.getIndexInParent())  # a parent read again is another proxy of the same control
        except Exception:  # noqa: BLE001
            at = next(i for i, c in enumerate(siblings) if c == acc)
        if not 0 <= at < len(siblings):
            return ""
    except Exception:  # noqa: BLE001 - not in a form, or the window changed
        return ""
    for prev in reversed(siblings[:at]):
        try:
            role, name = prev.getRoleName(), (prev.name or "").strip()
        except Exception:  # noqa: BLE001
            return ""
        if role == "label" and name.endswith(":"):
            return name.rstrip(":").strip()
        if name or role not in ("panel", "filler", "separator"):
            return ""  # another control or a unit ("cm") comes first: not this field's label
    return ""


def _combo_options(acc: Any) -> list[str]:
    """The options of a combo box whose popup is a list (Java, Qt): its entries, named, also while it is closed.
    A combo box whose popup is a menu (GTK) gives none: its menu items are picked by clicking."""
    level = [acc]
    for _ in range(5):
        nxt = []
        for a in level:
            try:
                kids = [a.getChildAtIndex(i) for i in range(min(a.childCount, 20))]
            except Exception:  # noqa: BLE001
                return []
            for k in kids:
                try:
                    role = k.getRoleName()
                except Exception:  # noqa: BLE001
                    continue
                if role == "menu item":
                    return []
                if role == "list":
                    try:
                        names = [(k.getChildAtIndex(i).name or "").strip() for i in range(min(k.childCount, 200))]
                    except Exception:  # noqa: BLE001
                        return []
                    return names if names and all(names) else []
                nxt.append(k)
        level = nxt
    return []


GROUP_ROLES = ("frame", "internal frame", "panel", "grouping", "tool bar")


def _role(acc: Any) -> str:
    try:
        return acc.getRoleName()
    except Exception:  # noqa: BLE001 - it closed
        return ""


def _has_text_box(frame: Any, most: int = 400) -> bool:
    """Whether a window shows a field to type into. True when it cannot be told."""
    import pyatspi

    stack = [frame]
    try:
        while stack and most:
            acc, most = stack.pop(), most - 1
            for i in range(min(acc.childCount, 40)):
                child = acc.getChildAtIndex(i)
                if child is None or not child.getState().contains(pyatspi.STATE_SHOWING):
                    continue
                if child.getRoleName() in ("text", "entry"):
                    return True
                if child.getRoleName() not in ("table", "tree table", "list box"):
                    stack.append(child)
    except Exception:  # noqa: BLE001 - it closed
        return True
    return False


def _parent_role(acc: Any) -> str:
    try:
        return _role(acc.parent) if acc.parent is not None else ""
    except Exception:  # noqa: BLE001
        return ""


def _number_boxes(elements: list[Element]) -> None:
    """The second box of a slide with the same name gets a number: a slide with two columns has two boxes called
    PresentationOutliner, and only one of them could be written to."""
    seen: dict[str, int] = {}
    for e in elements:
        if e.attrs.get("box") == "slide":
            seen[e.name] = seen.get(e.name, 0) + 1
            if seen[e.name] > 1:
                e.name = f"{e.name} {seen[e.name]}"


def _box_text(acc: Any) -> str | None:
    """The text of a box on a slide, a line for each paragraph; None for a shape that holds no text."""
    try:
        kids = [acc.getChildAtIndex(i) for i in range(min(acc.childCount, 60))]
        if not kids or any(k.getRoleName() not in ("paragraph", "heading", "list item") for k in kids):
            return None
        return "\n".join(k.queryText().getText(0, -1).strip() for k in kids).strip()
    except Exception:  # noqa: BLE001 - the slide changed while it was read
        return None


def _drop_down(acc: Any) -> Any:
    """The combo box that a nameless toggle button stands for: LibreOffice hides the real one and shows a button next to
    it that opens a list. None for any other button."""
    import pyatspi

    try:
        parent = acc.parent
        near = [parent.getChildAtIndex(i) for i in range(min(parent.childCount, 6))] if parent is not None else []
        return next((o for o in near if o is not None and o.getRoleName() == "combo box"
                     and not o.getState().contains(pyatspi.STATE_SHOWING)), None)
    except Exception:  # noqa: BLE001 - the window changed
        return None


def _label_left(acc: Any, climb: bool = True) -> str:
    """The label a person reads for a field nothing in the tree names: the nearest one to its left on the same line,
    next to it in the same panel ("Name:" in HomeBank's Edit Payee), when it ends in a colon."""
    try:
        parent, box = acc.parent, _extents(acc)
        while parent is not None and parent.getRoleName() in ("scroll pane", "viewport"):  # a field of several lines
            acc, parent = parent, parent.parent
            box = _extents(acc) or box
        near = [parent.getChildAtIndex(i) for i in range(min(parent.childCount, 60))] if parent is not None and box else []
    except Exception:  # noqa: BLE001 - the window changed
        return ""
    best: tuple[int, str] | None = None
    for other in near:
        try:
            while other is not None and other.childCount == 1 and other.getRoleName() in ("panel", "filler"):
                other = other.getChildAtIndex(0)  # a label in a box of its own, for its tooltip: Inkscape's "O:"
            name = (other.name or "").strip() if other is not None and other.getRoleName() == "label" else ""
            at = _extents(other) if name.endswith(":") else None
        except Exception:  # noqa: BLE001
            continue
        if not at or at[0] + at[2] > box[0] + 2 or at[1] + at[3] <= box[1] or at[1] >= box[1] + min(box[3], 40):
            continue
        gap = box[0] - (at[0] + at[2])
        if best is None or gap < best[0]:
            best = gap, name.rstrip(": ")
    if best is None and climb and parent is not None and parent.getRoleName() in ("panel", "filler", "text", "password text"):
        with contextlib.suppress(Exception):  # the field has a box of its own, with its buttons: the label is beside that box
            if not any(k is not None and k != acc and k.getRoleName() in (*FORM_FIELD_ROLES, "password text", "label") for k in near):
                return _label_left(parent, climb=False)
    return best[1] if best else ""


def _menu_options(acc: Any) -> list[str]:
    """The options of a combo box whose popup is a menu (GTK), also while it is closed. They are picked by opening it
    and clicking the entry."""
    try:
        menu = next((k for k in (acc.getChildAtIndex(i) for i in range(min(acc.childCount, 4)))
                     if k is not None and k.getRoleName() == "menu"), None)
        items = [menu.getChildAtIndex(i) for i in range(min(menu.childCount, 200))] if menu is not None else []
        names = [(i.name or "").strip() for i in items if i.getRoleName() in ("menu item", "check menu item")]
    except Exception:  # noqa: BLE001
        return []
    return list(dict.fromkeys(n for n in names if n))


def _pick_option(acc: Any, option: str) -> bool:
    """Picks an option of a combo box whose popup is a list, by its place in the list (the combo box's
    selection), as a click on it would: a closed Java popup has no place on the screen to click."""
    names = _combo_options(acc)
    want = option.strip().lower()
    at = next((i for i, n in enumerate(names) if n.lower() == want), None)
    if at is None:  # as an agent types it: "Balsa (0.17 g/cm3)" or "Balsa" for "Balsa (0.17 g/cm\u00b3)", when only one fits
        plain = [" ".join(unicodedata.normalize("NFKC", n).lower().split()) for n in names]
        short = " ".join(unicodedata.normalize("NFKC", want).split())
        fits = [i for i, n in enumerate(plain) if n == short] or [i for i, n in enumerate(plain) if n.startswith(short + " ")]
        at = fits[0] if len(fits) == 1 else None
    if at is None:
        return False
    try:
        return bool(acc.querySelection().selectChild(at))
    except Exception:  # noqa: BLE001
        return False


def _push_children(stack: list, acc: Any, path: str, depth: int, role: str, shift: Any, in_table: bool) -> None:
    """Puts the children of a tree row on the walk's stack, in order (the stack is read from its end)."""
    if depth >= MAX_DEPTH:
        return
    try:
        n = acc.childCount
    except Exception:  # noqa: BLE001
        return
    for ci in reversed(range(min(n, 200))):
        try:
            child = acc.getChildAtIndex(ci)
        except Exception:  # noqa: BLE001
            continue
        if child is not None:
            stack.append((child, f"{path}.{ci}", depth + 1, role, shift, True, in_table))


def _tooltip_title(acc: Any) -> str:
    """The row of a Java tree (JTree) is drawn by its renderer, here a nameless panel; its text is only in the
    tooltip ('<html><b>Nose cone</b> (13.2 g)'). Its bold part, else its first line, names the row."""
    try:
        text = acc.description or ""
    except Exception:  # noqa: BLE001
        return ""
    if "<" in text:
        bold = re.search(r"<b>(.*?)</b>", text, re.IGNORECASE | re.DOTALL)
        text = bold.group(1) if bold else re.sub(r"<br\s*/?>", "\n", text, flags=re.IGNORECASE)
        text = html.unescape(re.sub(r"<[^>]+>", "", text))
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    return lines[0][:80] if lines else ""


def _active(frame: Any) -> bool:
    import pyatspi

    try:
        return bool(frame.getState().contains(pyatspi.STATE_ACTIVE))
    except Exception:  # noqa: BLE001
        return False


def _described(acc: Any) -> str:
    """A control's tooltip, as its name when it has none: GIMP's icon buttons are known only by it ("Delete this
    layer", "Lock pixels"). The first line, without the shortcut hints that follow."""
    try:
        text = (acc.description or "").strip()
    except Exception:  # noqa: BLE001
        return ""
    return text.splitlines()[0].strip()[:80] if text else ""


def _single_line(acc: Any) -> bool:
    import pyatspi

    try:
        return bool(acc.getState().contains(pyatspi.STATE_SINGLE_LINE))
    except Exception:  # noqa: BLE001
        return False


def _name_fields(elements: list[Element], said: list[tuple[str, tuple[int, int, int, int]]]) -> None:
    """Names the fields nothing in the tree names after the text a person reads beside them on the same line: "Columns" and
    "Rows" of Typora's Insert Table, both nameless, so no tool could say which one it types in. With nothing beside them, after
    the text right above ("Fee" and "Wage" over the two fields of an offer: a tool typed the wage over the fee)."""
    for el in elements:
        if el.name or not el.bbox or el.role not in FORM_FIELD_ROLES or "editable" not in el.states or not 12 <= el.bbox[3] <= 45:
            continue
        x, y, _, h = el.bbox
        beside = [(x - (b[0] + b[2]), text) for text, b in said if abs((b[1] + b[3] / 2) - (y + h / 2)) <= 6 and 0 <= x - (b[0] + b[2]) <= 40]
        above = [(y - (b[1] + b[3]), text) for text, b in said if x - 2 <= b[0] and b[0] + b[2] <= x + el.bbox[2] + 2 and -2 <= y - (b[1] + b[3]) <= 16]
        near = min(beside or above, default=None)
        if near and re.search(r"[^\W\d_]{2,}", name := near[1].strip().rstrip(": ")):
            el.name = name
            el.attrs["nameless"] = "1"  # a tool learned before knows it as the field without a name


def _name_captioned(elements: list[Element], said: list[tuple[str, tuple[int, int, int, int]]]) -> None:
    """Names the buttons without a name after the caption right under them: the big buttons at the side of Planner (Gantt, Tasks,
    Resources), four alike in the tree, were "toggle button ''" each, and no tool could say which view it opens. Only when
    two or more of one kind have one: a text that happens to be under a button is no caption."""
    found: dict[str, list[tuple[Element, str]]] = {}
    for el in elements:
        if el.name or not el.bbox or el.role not in ("toggle button", "push button", "radio button"):
            continue
        x, y, w, h = el.bbox
        under = [(b[1] - (y + h), text) for text, b in said
                 if -2 <= b[1] - (y + h) <= 14 and abs((b[0] + b[2] / 2) - (x + w / 2)) <= 6 and b[2] <= w + 30]
        if under and re.search(r"[^\W\d_]{2,}", name := " ".join(min(under)[1].split())) and len(name) <= 30:
            found.setdefault(el.role, []).append((el, name))
    for named in found.values():
        if len(named) > 1 and len({n for _, n in named}) == len(named):
            for el, name in named:
                el.name = name
                el.attrs["nameless"] = "1"


def _without_frame(pairs: list[tuple[Element, Any]]) -> list[tuple[Element, Any]]:
    """The screen without the buttons that make a window small or large, as on Windows and the Mac. A GTK app draws its own title
    bar, so they are in the tree: an agent pressed "Minimize" to see what it does, and then saw no window. Close stays: some
    dialogs have nothing else to close them."""
    size = {"Minimize", "Maximize", "Restore"}
    bars = {(e.window, e.path.rpartition(".")[0]) for e, _ in pairs if e.role == "push button" and e.name == "Minimize"}
    return [p for p in pairs if not (p[0].role == "push button" and p[0].name in size and (p[0].window, p[0].path.rpartition(".")[0]) in bars)]


def _keep_names(elements: list[Element], told: dict[tuple[str, str], str], changing: set[str]) -> None:
    """A field named after the text above it loses that name when the text changes: "Type an expression here" stands over the
    input of SpeedCrunch until the first result is there. The same field at the same place keeps the name, or is found by it."""
    for el in elements:
        if el.role not in FORM_FIELD_ROLES or el.name and not el.attrs.get("nameless"):
            continue
        key = (el.window.lstrip("*"), el.path)
        was = told.setdefault(key, el.name) if el.name else told.get(key, "")
        if was and (not el.name or any(t.strip().rstrip(": ") == el.name for t in changing)):
            el.name, el.attrs["nameless"] = was, "1"
        elif was and was != el.name:
            el.attrs.setdefault("tooltip", was)


def _entries(labels: list[tuple[Element, Any]], controls: list[Element]) -> list[tuple[Element, Any]]:
    """The labels that are the entries of a side menu: five or more under each other, evenly spaced, with no control in
    their rows. Swing apps build such menus from labels, which say nothing of taking a click (Properties, Open, Save on the
    File page of PDF Studio Viewer)."""
    columns: dict[tuple[str, int, int], list[tuple[Element, Any]]] = {}
    for el, acc in labels:
        columns.setdefault((el.window, el.bbox[0], el.bbox[3]), []).append((el, acc))
    out = []
    for column in columns.values():
        column.sort(key=lambda c: c[0].bbox[1])
        steps = [b[0].bbox[1] - a[0].bbox[1] for a, b in zip(column, column[1:])]
        usual = max(set(steps), key=steps.count) if steps else 0
        even = sum(abs(s - usual) <= 2 for s in steps)
        if len(column) < 5 or usual < column[0][0].bbox[3] or even < 0.75 * len(steps) or any(el.name.endswith(":") for el, _ in column):
            continue
        beside = [c.bbox for c in controls if c.window == column[0][0].window and c.bbox and c.role in FORM_FIELD_ROLES]
        out += [(el, acc) for el, acc in column if not any(b[1] < el.bbox[1] + el.bbox[3] and el.bbox[1] < b[1] + b[3] for b in beside)]
    return out


def _front_window() -> tuple[str, tuple[int, int, int, int] | None]:
    """The title and the place of the window the window manager has in front."""
    if shutil.which("xwininfo") is None:
        return "", None
    try:
        wid = xdotool("getactivewindow").strip()
        told = _run(["xwininfo", "-id", wid]).stdout
        nums = [int(re.search(rf"{k}:\s+(-?\d+)", told)[1]) for k in ("Absolute upper-left X", "Absolute upper-left Y", "Width", "Height")]
        return xdotool("getwindowname", wid).strip(), (nums[0], nums[1], nums[2], nums[3])
    except Exception:  # noqa: BLE001 - no window manager, or no window
        return "", None


def _menu_top(path: str, item: Any) -> str | None:
    """The path of the outermost menu a shown menu item is in, None for an entry that is not in one (a menu bar can hold
    an entry without a menu of its own, which is always shown)."""
    top, acc = None, item
    if item is None:  # read from the screen (see _drawn_menu)
        return path.rsplit(".", 1)[0]
    while "." in path:
        try:
            acc = acc.parent
            role = acc.getRoleName() if acc is not None else ""
        except Exception:  # noqa: BLE001 - it closed
            break
        path = path.rsplit(".", 1)[0]
        if role in ("menu", "popup menu"):
            top = path
        elif role not in MENU_ITEM_ROLES:
            break
    return top


def _has_focus(acc: Any) -> bool:
    import pyatspi

    try:
        return bool(acc.getState().contains(pyatspi.STATE_FOCUSED))
    except Exception:  # noqa: BLE001
        return False


def _focus_within(acc: Any, depth: int = 3) -> bool:
    """The control has the keyboard, or the box inside it has: Java says it of a spinner's text field only."""
    if _has_focus(acc):
        return True
    try:
        return depth > 0 and any(_focus_within(acc.getChildAtIndex(i), depth - 1) for i in range(min(acc.childCount, 4)))
    except Exception:  # noqa: BLE001
        return False


def _window_classes(app: dict[str, Any]) -> str:
    """What an app's windows call themselves, as a pattern for xdotool. One app can use two names: LibreOffice's main
    window is of class libreoffice, its file dialog and the names that one suggests are of class soffice."""
    names = [str(app.get(k) or "") for k in ("wm_class", "atspi_name")]
    return "|".join(dict.fromkeys(n for n in names if n)) or str(app.get("process") or "")


class _Popups:
    """The menus open on the screen, as X windows: GTK2 apps (GIMP 2.10, Inkscape 0.92) never set SHOWING on the
    items of a popup menu, open or not, and keep a closed menu's last position. An item counts as shown when it lies
    in a visible window of the app whose type is a popup or dropdown menu. Read once per snapshot, and only when a
    snapshot has such an item."""

    MENU_TYPES = ("_NET_WM_WINDOW_TYPE_POPUP_MENU", "_NET_WM_WINDOW_TYPE_DROPDOWN_MENU")

    LIST_TYPES = ("_NET_WM_WINDOW_TYPE_COMBO", *MENU_TYPES)  # what a field suggests while it is typed in

    def __init__(self, wm_class: str, types: tuple[str, ...] = MENU_TYPES) -> None:
        self.wm_class, self.types = wm_class, types
        self._rects: list[tuple[int, int, int, int]] | None = None

    def rects(self) -> list[tuple[int, int, int, int]]:
        if self._rects is None:
            self._rects = []
            if self.wm_class and shutil.which("xprop"):
                try:
                    ids = xdotool("search", "--onlyvisible", "--class", self.wm_class).split()
                    for wid in ids[:30]:
                        kind = _run(["xprop", "-id", wid, "_NET_WM_WINDOW_TYPE"]).stdout
                        if any(t in kind for t in self.types) or (self.types == self.LIST_TYPES and self._unmanaged(wid, kind)):
                            geo = xdotool("getwindowgeometry", wid)
                            pos = re.search(r"Position: (-?\d+),(-?\d+)", geo)
                            size = re.search(r"Geometry: (\d+)x(\d+)", geo)
                            if pos and size:
                                self._rects.append((int(pos[1]), int(pos[2]), int(size[1]), int(size[2])))
                except Exception:  # noqa: BLE001 - no X tools: such items stay hidden, as before
                    pass
        return self._rects

    @staticmethod
    def _unmanaged(wid: str, kind: str) -> bool:
        """Qt 5 opens its list of suggestions as a normal window that the window manager is told to leave alone. The first click
        on "Save" then only closed the list, and a file that was there already was never saved over."""
        return "_TOOLTIP" not in kind and "_NORMAL" in kind and "Override Redirect State: yes" in _run(["xwininfo", "-id", wid]).stdout

    def contain(self, x: float, y: float) -> bool:
        return any(rx <= x < rx + rw and ry <= y < ry + rh for rx, ry, rw, rh in self.rects())


def _field_in_cell(box: tuple[int, int, int, int]) -> bool:
    """Whether a cell of a selected row has a field open in it: the field has a ground of its own, where the row next to it has
    the colour of the selection. Toolkits leave this field out of the accessibility tree (GTK) or name it as they like."""
    x, y, w, h = box
    left = max(0, x - 60)
    image = _grab(left, y + h // 4, w + (x - left) + 60, max(1, h // 2))
    if image is None:
        return False

    def ground(part: Any) -> tuple[int, ...]:
        return max(part.getcolors(part.width * part.height) or [(0, (0, 0, 0))])[1]
    inside = image.crop((x - left + w // 3, 0, x - left + w - 2, image.height))
    sides = [image.crop(c) for c in ((0, 0, max(1, x - left - 12), image.height), (x - left + w + 12, 0, image.width, image.height)) if c[2] - c[0] > 4]
    own = ground(inside)
    return bool(sides) and all(sum(abs(a - b) for a, b in zip(own, ground(s), strict=True)) > 60 for s in sides)


SETTINGS_BYTES = 5_000_000
_NO_SETTINGS = {".config", ".cache", ".local", ".dbus", ".runtime", ".ssh", ".gnupg", ".mozilla", ".thunderbird", "mimeapps.list", "pulse", "fontconfig", "openbox"}
_kept_settings: dict[str, dict[Path, dict[Path, bytes] | None]] = {}  # of each app this process opened


def settings_files(home: Path) -> dict[Path, dict[Path, bytes] | None]:
    """What each folder or file of settings in a home holds: those in ~/.config and the hidden ones beside it. None: too big to keep."""
    out: dict[Path, dict[Path, bytes] | None] = {}
    for top in [*(home / ".config").glob("*"), *home.glob(".*")]:
        if top.name in _NO_SETTINGS or top.is_symlink():
            continue
        held: dict[Path, bytes] | None = {}
        size = 0
        with contextlib.suppress(OSError):
            for file in [top] if top.is_file() else top.rglob("*"):
                if file.is_symlink() or not file.is_file():
                    continue
                size += file.stat().st_size
                if size > SETTINGS_BYTES:
                    held = None
                    break
                held[file] = file.read_bytes()
        out[top] = held
    return out


def links_noted() -> dict[str, str]:
    """On a private desktop a link or a folder that an app opens is only noted, in ~/.local/share/nightskill/links.txt. A browser
    came up over Freeplane with its own first questions, stayed in front, and no menu of the app could be reached any more."""
    if not own_home():
        return {}
    home = Path.home()
    opener, apps, mime = home / ".local/share/nightskill/open-link", home / ".local/share/applications", home / ".config/mimeapps.list"
    try:
        if not opener.is_file():
            for folder in (opener.parent, apps, mime.parent):
                folder.mkdir(parents=True, exist_ok=True)
            opener.write_text('#!/bin/sh\necho "$1" >> "$(dirname "$0")/links.txt"\n')
            opener.chmod(0o755)
            kinds = ("x-scheme-handler/http", "x-scheme-handler/https", "x-scheme-handler/mailto", "text/html", "inode/directory")
            (apps / "nightskill-link.desktop").write_text(
                f"[Desktop Entry]\nType=Application\nName=Links\nNoDisplay=true\nExec={opener} %u\nMimeType={';'.join(kinds)};\n")
            if not mime.exists():
                mime.write_text("[Default Applications]\n" + "".join(f"{k}=nightskill-link.desktop\n" for k in kinds))
    except OSError:
        return {}
    return {"BROWSER": str(opener)}


def own_tmp() -> dict[str, str]:
    """The folder for temporary files of an app on a private desktop. Apps that open only once keep a lock and a socket in
    /tmp: with your own copy open, or another private desktop, KeePassXC only told that one to come to the front."""
    folder = os.environ.get("XDG_RUNTIME_DIR", "")
    if not own_home() or not folder or len(folder) > 70:  # a socket's path has at most 107 characters
        return {}
    try:
        os.makedirs(f"{folder}/tmp", mode=0o700, exist_ok=True)
    except OSError:
        return {}
    return {"TMPDIR": f"{folder}/tmp"}


def _has_submenu(acc: Any) -> bool:
    """Whether a menu item opens another menu: a Qt item then has that menu as its child, also while it is closed."""
    try:
        return any(acc.getChildAtIndex(i).getRoleName() in ("popup menu", "menu") for i in range(min(acc.childCount, 2)))
    except Exception:  # noqa: BLE001
        return False


def _open_menu_item(acc: Any, state_set: Any, popups: _Popups) -> bool:
    """An item of a GTK2 menu that is open on the screen (see _Popups)."""
    import pyatspi

    if not state_set.contains(pyatspi.STATE_VISIBLE):
        return False
    try:
        ext = acc.queryComponent().getExtents(pyatspi.DESKTOP_COORDS)
    except Exception:  # noqa: BLE001
        return False
    return ext.width > 1 and ext.height > 1 and popups.contain(ext.x + ext.width / 2, ext.y + ext.height / 2)


def _document_text(acc: Any, limit: int = 2000) -> str:
    """The text of a document, paragraph by paragraph (the document node itself has none)."""
    parts: list[str] = []
    total = 0
    for i in range(min(acc.childCount, 200)):
        try:
            ti = acc.getChildAtIndex(i).queryText()
            text = ti.getText(0, min(ti.characterCount, limit)) if ti.characterCount else ""
        except Exception:  # noqa: BLE001
            continue
        parts.append(text)
        total += len(text)
        if total >= limit:
            break
    return "\n".join(parts).strip()[:limit]


def _has_window(pid: int) -> bool:
    try:
        return bool(xdotool("search", "--onlyvisible", "--pid", str(pid)))
    except Exception:  # noqa: BLE001 - no xdotool, or it timed out: not read
        return False


def _descends_from(pid: int, root: int, depth: int = 6) -> bool:
    """Whether process `pid` is a child (or grandchild...) of `root`, from /proc."""
    for _ in range(depth):
        try:
            stat = Path(f"/proc/{pid}/stat").read_text()
            pid = int(stat.rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            return False
        if pid == root:
            return True
        if pid <= 1:
            return False
    return False


def _group(leader: int) -> list[int]:
    """The processes of a process group."""
    out = []
    for stat in Path("/proc").glob("[0-9]*/stat"):
        with contextlib.suppress(OSError, IndexError, ValueError):
            if int(stat.read_text().rsplit(")", 1)[1].split()[2]) == leader:
                out.append(int(stat.parent.name))
    return out


def _wait_gone(pids: list[int], seconds: float = 5.0) -> None:
    """Waits until the processes have ended, and stops for good those that do not end."""
    def running(pid: int) -> bool:
        try:
            return Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[0] != "Z"
        except (OSError, IndexError):
            return False
    until = time.monotonic() + seconds
    while (left := [p for p in pids if running(p)]) and time.monotonic() < until:
        time.sleep(0.1)
    for p in left:
        try:
            os.kill(p, 9)
        except OSError:
            continue


def _kill_on_display(process: str, display: str | None = None) -> list[int]:
    """Stop the app's processes that run on this slot's display, and say which. Slots on one machine (several Xvfb
    displays) run the same program: a plain pkill would close the app in every other slot as well."""
    display = display if display is not None else os.environ.get("DISPLAY", "")
    proc = Path("/proc")
    if not display or not proc.is_dir():
        _run(["pkill", "-x", process])
        return []
    want = f"DISPLAY={display}".encode()
    stopped = []
    for d in proc.iterdir():
        if not d.name.isdigit():
            continue
        try:
            if (d / "comm").read_text().strip() != process[:15]:
                continue
            if want not in (d / "environ").read_bytes().split(b"\0"):
                continue
            os.kill(int(d.name), 15)
            stopped.append(int(d.name))
        except (OSError, ValueError):
            continue
    return stopped


def _labelled_by(acc: Any) -> str:
    """Name of the label that describes an unnamed control (AT-SPI LABELLED_BY relation). The entry of a
    combo box with a history (LibreOffice's "Find" and "Replace" fields) has no relation itself: the combo box
    next to it, or the box that holds them, has it. Without this both fields are "text ''" and a tool cannot
    tell them apart."""
    own = _label_of(acc)
    if own:
        return own
    try:
        if acc.getRoleName() not in ("text", "entry", "password text"):
            return ""
        parent = acc.parent
        if parent is None:
            return ""
        near = [parent] + [parent.getChildAtIndex(i) for i in range(min(parent.childCount, 6))]
        for other in near:
            if other is None or other == acc or other.getRoleName() not in ("combo box", "panel", "filler"):
                continue
            label = _label_of(other)
            if label:
                return label
    except Exception:  # noqa: BLE001
        pass
    return ""


def _label_of(acc: Any) -> str:
    try:
        import pyatspi

        for rel in acc.getRelationSet():
            if rel.getRelationType() == pyatspi.RELATION_LABELLED_BY and rel.getNTargets():
                target = rel.getTarget(0)
                return (target.name or "").strip().rstrip(":").replace("~", "")
    except Exception:  # noqa: BLE001
        pass
    return ""


def _screen_size() -> tuple[int, int]:
    out = xdotool("getdisplaygeometry").split()
    if len(out) == 2:
        return int(out[0]), int(out[1])
    return 1280, 800
