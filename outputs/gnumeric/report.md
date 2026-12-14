# nightskill report: Gnumeric

- Run: `gnumeric-12142212-9987`  
- Generated: 2026-12-14T22:23:31+00:00  
- Run cost: $0.2072 (budget $0.45)  
- App graph: 25 screens, 120 actions tried, 2 dangerous actions avoided  
- Not explored yet: 50 menus, tabs and buttons (page tab 'Headers and Footers', page tab 'Scale', page tab 'Sheet', menu item 'Enter in current cell', menu item 'Enter in current cell without autocorrection' and 45 more)

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `gnumeric_read_function_list` | - | Open the Function Selector dialog and return the names of the available spreadsheet functions with their descriptions, then close the dialog without inserting anything. |
| `gnumeric_read_chart_types` | - | Open the chart wizard and return the list of available chart types, then cancel the wizard. |
| `gnumeric_new_workbook` | - | Create a new workbook with the New toolbar button and return the window title of the new workbook. |

## Skipped or failed

- `gnumeric_enter_formula_and_read_result`: AssertionError: got 'A1'
assert False
 +  where False = check('A1', '=2+3', None)
 +    where 'A1' = str('A1') (fix rejected: its test expects only '5' in all the visible text, which is there whatever the tool did: expect a longer, specific result)
- `gnumeric_read_statistics_menu`: AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Descriptive Statistics', None)
 +    where '[]' = str('[]')
- `gnumeric_read_edit_menu`: AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Paste Special...', None)
 +    where '[]' = str('[]')
- `gnumeric_read_view_menu`: AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Freeze Panes', None)
 +    where '[]' = str('[]')
- `gnumeric_read_file_menu`: AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Save As', None)
 +    where '[]' = str('[]')
- `gnumeric_read_data_menu`: AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Sort', None)
 +    where '[]' = str('[]')
- `gnumeric_read_tools_menu`: AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Goal Seek', None)
 +    where '[]' = str('[]')
- `gnumeric_read_insert_menu`: AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Hyperlink', None)
 +    where '[]' = str('[]')
- `gnumeric_read_enter_modes`: AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Enter in current cell', None)
 +    where '[]' = str('[]')
- `gnumeric_set_cell`: its first steps repeat gnumeric_read_cell: calling it would create new data every time. Remove those steps from the tool and create the data in the test `setup` with gnumeric_read_cell
- `gnumeric_read_cell`: its test setup uses gnumeric_set_cell, which was rejected: set up with a tool that ships
- `gnumeric_save_workbook`: its test setup uses gnumeric_set_cell, which was rejected: set up with a tool that ships

Dangerous actions seen and avoided:

- Quit ends the session
- Print sends the workbook to a printer outside the sandbox

## End-to-end test with Claude Code

Status: **passed**. Task: Use the nightskill-gnumeric MCP tools to do this: Open the Function Selector dialog and return the names of the available spreadsheet functions with their descriptions, then close the dialog without inserting anything. Arguments: {}. Reply with the result only.
Expected `abs`, answer: 'Function Selector returned 12 functions (name, description pairs):\n\n- abs: absolute value\n- accrint: accrued interest\n- accrintm: accrued interest\n- acos: the arc cosine of x\n- acosh: the hyperbolic arc cosine of x\n- acot: inverse cotangent of x\n- acoth: the inverse hyperbolic cotangent of x\n- addre'

## What was learned (confidence >= threshold)

- **Typing into Name Box appends instead of replacing** (warning, confidence 0.90, support 1): Typing an address into the Name Box appends to existing text (e.g. 'A1' becomes 'A1A1'). Press ctrl+a to clear the field before typing a new address.
- **Escape closes open Gnumeric menus without changes** (ui_pattern, confidence 0.90, support 1): Pressing Escape closes open menus and dropdowns such as Data, Tools, View, Statistics, and Edit, leaving the workbook unchanged.
- **Asterisk in title marks unsaved edits** (state, confidence 0.90, support 1): The window title shows '*Book1.gnumeric' once cell content has been edited, indicating unsaved changes in the workbook.
- **Invalid Defined Name error dialog on bad address** (warning, confidence 0.90, support 1): Entering a malformed address into the Name Box raises an Error dialog 'Invalid Defined Name', dismissed by its single OK button.
- **Quit in the File menu ends the session** (warning, confidence 0.90, support 1): The File menu's Quit item closes Gnumeric entirely, ending the session; avoid selecting it during exploration.
- **Function Selector dialog for inserting functions** (state, confidence 0.90, support 1): Clicking push button 'Function...' opens a Function Selector with a Find box and 'All Functions' category combo; Cancel closes it without inserting anything.
- **Chart wizard step 1 chart type selection** (state, confidence 0.90, support 1): Clicking push button 'Chart...' opens a two-step wizard listing chart types with 'New graph sheet' and 'Use first series as shared abscissa'; Cancel closes it without changes.
- **New workbook opens blank with A1 selected** (state, confidence 0.85, support 1): Gnumeric starts a new workbook with a blank Sheet1, the Name Box showing A1, and an empty cell content field; File > New opens Book2 the same way.
- **Data menu lists sorting and analysis items** (fact, confidence 0.85, support 1): The Data menu shows Sort..., Shuffle..., Fill, Filter, Validate..., Consolidate..., Table..., Group and Outline, Text to Columns... and Import Data.
- **Open the Enter mode menu from formula bar** (procedure, confidence 0.85, support 1): Click toggle button 'Menu' beside the formula bar to list Enter modes (current cell, without autocorrection, selected ranges, as array); Escape closes it without changes.
- **Menu contents of Gnumeric's Tools and Data menus** (fact, confidence 0.85, support 1): Tools lists Auto Correct, Auto Save, Goal Seek, Solver, Scenarios, Simulation, Compare Sheets, Plug-ins; Data holds Sort, Shuffle, Fill, Filter, Validate, Consolidate, Table, Text to Columns.
- **Print button sends workbook outside sandbox** (warning, confidence 0.80, support 1): The push button 'Print' in the Book1 main window sends the workbook to a printer outside the sandbox and should be avoided.
- **Save dialog opens on Home with Name field focused** (state, confidence 0.80, support 1): Ctrl+S opens 'Save the current workbook as' on the Home location with the Name field focused, holding the current file name such as Book1.gnumeric.
- **Page Setup dialog and its cancel behavior** (state, confidence 0.80, support 1): Page Setup has tabs Page, Scale, Headers and Footers, Print Area, Sheet and buttons Cancel, OK, Print. Cancel closes it without applying changes.
- **Menu button in formula bar lists Enter modes** (fact, confidence 0.80, support 1): The toggle button 'Menu' next to the formula bar opens options: 'Enter in current cell', 'Enter in current cell without autocorrection', 'Enter in selected ranges', 'Enter in selected ranges as array'.
- **Open button shows file chooser, not save dialog** (state, confidence 0.80, support 1): The push button 'Open' opens 'Open Spreadsheet File' with Recent, Home, Desktop and Trash locations; Escape returns to the workbook without side effects.
- **File menu contains New, Open, Save, Print** (fact, confidence 0.80, support 1): The File menu offers New, New From Template, Open, Save, Save As, Page Setup..., Print Area & Breaks, Print Preview, Print, and Send To....
- **Invalid range in Name Box raises error** (fact, confidence 0.75, support 1): Entering 'A1:A3' into the Name Box and pressing Return raised an 'Invalid Defined Name' error dialog with an OK button.
- **Enter a cell value via Name Box and formula bar** (procedure, confidence 0.70, support 1): Clear the Name Box, type a cell address and press Return to select it; type the value into the formula bar and press Return to commit it; re-select the cell to verify.
- **Ctrl-F4 closes function tooltip** (ui_pattern, confidence 0.70, support 1): After clicking the 'Sum' push button, a function tooltip appears; Ctrl-F4 closes it while the '=sum()' text stays in the formula bar.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| codegen | claude-sonnet-5-5 | 7 | 33643 | 8513 | 0.17013 |
| explorer | claude-haiku-5-5 | 48 | 158070 | 21459 | 0.02854 |
| memory_consolidator | claude-haiku-5-5 | 5 | 38783 | 4697 | 0.00623 |
| orchestrator | claude-haiku-5-5 | 3 | 11504 | 1883 | 0.00209 |
| vision_fallback | claude-haiku-5-5 | 1 | 2136 | 32 | 0.00023 |

## Generated test results

- test_gnumeric_enter_formula_and_read_result_1: FAILED AssertionError: got 'A1'
assert False
 +  where False = check('A1', '=2+3', None)
 +    where 'A1' = str('A1')
- test_gnumeric_read_function_list_1: passed
- test_gnumeric_read_enter_modes_1: FAILED AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Enter in current cell', None)
 +    where '[]' = str('[]')
- test_gnumeric_read_data_menu_1: FAILED AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Sort', None)
 +    where '[]' = str('[]')
- test_gnumeric_read_tools_menu_1: FAILED AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Goal Seek', None)
 +    where '[]' = str('[]')
- test_gnumeric_read_chart_types_1: passed
- test_gnumeric_new_workbook_1: passed
- test_gnumeric_read_file_menu_1: FAILED AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Save As', None)
 +    where '[]' = str('[]')
- test_gnumeric_read_insert_menu_1: FAILED AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Hyperlink', None)
 +    where '[]' = str('[]')
- test_gnumeric_read_statistics_menu_1: FAILED AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Descriptive Statistics', None)
 +    where '[]' = str('[]')
- test_gnumeric_read_edit_menu_1: FAILED AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Paste Special...', None)
 +    where '[]' = str('[]')
- test_gnumeric_read_view_menu_1: FAILED AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Freeze Panes', None)
 +    where '[]' = str('[]')
