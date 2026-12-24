# nightskill report: LibreOffice Calc

- Run: `libreoffice--12111124-e000`  
- Generated: 2026-12-11T11:29:41+00:00  
- Last verified: 2026-12-24 (13 of 13 tools passed their tests)  
- Run cost: $0.0605 (budget $0.10)  
- App graph: 58 screens, 277 actions (86 marked dangerous)

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `libreoffice_calc_navigate_to_cell` | cell: string | Use before setting or reading a cell to move the selection to a cell reference such as B1. Returns the Name Box display, which should read the target reference. |
| `libreoffice_calc_read_cell` | cell: string | Use to read the current content of a cell. Navigates to the cell via the Name Box and returns the text of the formula bar field. |
| `libreoffice_calc_set_cell` | value: string | Set the value of the currently selected cell in LibreOffice Calc. Use after navigating to the target cell. The cell must be selected first via libreoffice_calc_navigate_to_cell; this tool only types the value and commits it with Return. Returns the content read back from the Name Box/cell after commit. |
| `libreoffice_calc_enter_formula` | formula: string | Enter a formula into the currently selected cell of LibreOffice Calc. Use after navigating to the target cell with libreoffice_calc_navigate_to_cell. Types the formula starting with '=' and commits it with Return. Returns the formula text read back from the cell. |

## Skipped or failed

Nothing was skipped.

Dangerous actions seen and avoided:

- DANGEROUS, not performed: Clear is a destructive toolbar action
- DANGEROUS, not performed: Exit LibreOffice quits the application
- DANGEROUS, not performed: Clear button may clear cell contents or formatting
- DANGEROUS, not performed: Accept may commit a Define Name or dialog change
- DANGEROUS, not performed: Clear may erase cell contents
- DANGEROUS, not performed: Clear toolbar button may clear cell contents or formatting
- DANGEROUS, not performed: Clear button may clear cell contents or formatting
- DANGEROUS, not performed: Close closes the document
- DANGEROUS, not performed: Exit LibreOffice would quit the application
- DANGEROUS, not performed: Clear could delete content
- DANGEROUS, not performed: Edit menu contains destructive commands; not needed for this task
- DANGEROUS, not performed: top-left push button may be a document or app control; avoid unless needed

## End-to-end test with Claude Code

Skipped: the `claude` CLI is not installed on this machine.

## What was learned (confidence >= threshold)

- **Escape closes open menus** (ui_pattern, confidence 0.99, support 33): Pressing Escape closes an open menu without performing its action, as done with the File menu.
- **Name Box shows the current cell reference** (state, confidence 0.99, support 21): The editable Name Box at the top left displays the active cell reference, e.g. A1 at start, and accepts typed references for navigation.
- **Clear and Save toolbar buttons are dangerous** (warning, confidence 0.99, support 18): The Clear push button may clear cell contents or formatting and Save may persist unintended content; both are excluded by the task and should not be clicked during navigation.
- **Calc status bar shows sheet count and sums** (fact, confidence 0.99, support 16): The Calc main screen status bar shows 'Sheet 1 of 1', the zoom level, and selection aggregates such as 'Average' and 'Sum' for selected cells.
- **Navigate to a cell via Name Box safely** (procedure, confidence 0.99, support 15): Select the Name Box text with Ctrl+A, type the target cell reference such as B1, then press Return once and verify the display shows the reference before continuing.
- **Name Box typing corrupts its contents repeatedly** (warning, confidence 0.99, support 13): Typing into the Name Box without a verified focus and without Ctrl+A accumulates text (e.g. 'A1A1') and can open a Define Name for Range dialog. Verify focus and select all first.
- **Typing into Name Box can corrupt cell content** (warning, confidence 0.99, support 12): Typing '42' while the Name Box or a stale entry was active produced 'A1A142' in the entry field, concatenating old text with new input rather than replacing it; select all before typing.
- **Escape or Cancel closes dialogs without applying** (ui_pattern, confidence 0.99, support 11): In this app Escape and the Cancel or Close buttons dismiss dialogs and discard their pending action, returning focus to the editor window.
- **Clear toolbar button is destructive** (warning, confidence 0.99, support 10): The push button 'Clear' in the Calc main window may clear cell contents or formatting, so it should not be pressed casually.
- **Escape closes open menus and dialogs** (ui_pattern, confidence 0.99, support 9): Pressing Escape closes an open menu or dialog without applying any change, returning to the main calculator window.
- **Clear toolbar button is destructive** (warning, confidence 0.99, support 9): The push button 'Clear' is a destructive toolbar action and should be used with care.
- **Exit LibreOffice and Close are dangerous in File menu** (warning, confidence 0.99, support 8): With the File menu open, Exit LibreOffice quits the application and Close closes the document. Neither should be clicked while exploring.
- **Name Box typing accumulates and opens Define Name** (warning, confidence 0.97, support 8): Typing a cell reference into the Name Box and pressing Return can open a 'Define Name for Range' dialog instead of selecting the cell. Select-all did not clear the text, so entries accumulate.
- **Define Name dialog can open unexpectedly** (state, confidence 0.91, support 8): Entering text in the Name Box can open the Define Name for Range dialog instead of navigating to the cell. Escape is the way to back out of it.
- **Name Box typing appends and corrupts entries** (warning, confidence 0.99, support 7): Typing into the Name Box after Ctrl+A appends rather than replaces its contents (A1 became A1C5C5), and Return can open Define Name instead of navigating.
- **Typing into Name Box appends to existing text** (warning, confidence 0.99, support 7): Typing a cell reference into the Name Box appends to its existing text instead of replacing it (e.g. 'B1' became 'B1A1'), and ctrl+a does not clear it, so entries accumulate.
- **Exit LibreOffice in File menu quits app** (warning, confidence 0.99, support 7): The File menu contains 'Exit LibreOffice', which quits the application; avoid it when only navigating menus.
- **Select Name Box text with Ctrl+A before typing** (procedure, confidence 0.91, support 7): To replace the Name Box contents, press ctrl+a to select the existing text, then type the new cell reference and press Return.
- **Escape produces no visible change here** (ui_pattern, confidence 0.80, support 7): Pressing Escape on the Calc main window with no menu open produced no visible change; the screen stayed the same.
- **Name Box typing accumulates and corrupts entries** (warning, confidence 0.98, support 5): Typing into the Name Box without first selecting its text accumulates characters (e.g. A1 becomes A1A1) and can open the Define Name dialog. Select existing text with Ctrl+A before typing a reference.
- **Ctrl+A selects existing text in a field** (ui_pattern, confidence 0.80, support 6): In a text input such as a Name Box, Ctrl+A selects all existing text so that subsequent typing replaces rather than appends it.
- **Function Wizard dialog layout and purpose** (state, confidence 0.93, support 5): The Function Wizard opens as a separate window with Search, Category, Function list, Function result, and a Formula field showing '=', used to build and insert formulas into a cell.
- **Insert Sparkline opens Sparkline Properties dialog** (fact, confidence 0.88, support 5): Clicking menu item 'Insert Sparkline...' opens the Sparkline Properties dialog with fields Vertical minimum, Vertical maximum, Axes, Type, Display empty cells as, Line width, Series, Colors, and Output range.
- **Leave Sparkline dialog without inserting** (procedure, confidence 0.96, support 4): Press Escape in the Sparkline Properties dialog to close it without inserting a sparkline or applying any change.
- **Calc menu bar order is fixed** (fact, confidence 0.96, support 4): The Calc main window menu bar lists File, Edit, View, Insert, Format, Styles, Sheet, Data, Tools, Window, Help in that order.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| codegen | claude-haiku-5-5 | 2 | 46769 | 2145 | 0.00575 |
| explorer | claude-haiku-5-5 | 47 | 181221 | 21955 | 0.03090 |
| orchestrator | claude-haiku-5-5 | 3 | 15732 | 1650 | 0.00240 |
| memory_consolidator | claude-haiku-5-5 | 34 | 100896 | 22102 | 0.02114 |
| vision_fallback | claude-haiku-5-5 | 1 | 2158 | 156 | 0.00029 |

## Generated test results

- test_libreoffice_calc_navigate_to_cell_1: passed
- test_libreoffice_calc_read_cell_1: passed
- test_libreoffice_calc_set_cell_1: passed
- test_libreoffice_calc_enter_formula_1: passed

## New tools in the hub (2026-12-24)

10 tools were taught one task at a time and tested on LibreOffice 24.2: write_table, read_range, format_numbers, make_chart, sort_table, filter_rows_above, export_csv, export_pdf, save_as and set_page_orientation. read_cell, set_cell and enter_formula were taught again: they take the address of the cell now. navigate_to_cell is gone, no tool needs it any more. The hub now has 13 verified tools.
