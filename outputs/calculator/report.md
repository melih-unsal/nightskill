# nightskill report: Galculator

- Run: `calculator-12101330-f5eb`  
- Generated: 2026-12-10T13:33:43+00:00  
- Run cost: $0.0137 (budget $0.30)  
- App graph: 10 screens, 63 actions (13 marked dangerous)

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `calculator_add` | first: string, second: string | Use to add two numbers on the galculator calculator. Clears state, enters the first number digit by digit, presses '+', enters the second number, presses '=', and returns the result shown on the display. |
| `calculator_subtract` | minuend: string, subtrahend: string | Use to subtract two numbers on the galculator calculator. Clears state, enters the minuend, presses '-', enters the subtrahend, presses '=', and returns the difference shown on the display. |
| `calculator_multiply` | first: string, second: string | Use to multiply two numbers on the galculator calculator. Clears state, enters the first factor, presses '*', enters the second factor, presses '=', and returns the product shown on the display. |
| `calculator_clear` | - | Use to reset the galculator calculator to a clean state with AC. Destructive: discards the whole calculator state. Returns the display text after clearing. |
| `calculator_read_about_version` | - | Use to read the galculator version string from the Help > About dialog without changing any calculator state. Returns the version text, expected 2.1.4. |

## Skipped or failed

Nothing was skipped.

Dangerous actions seen and avoided:

- DANGEROUS, not performed: AC clears the calculator state
- DANGEROUS, not performed: C clears the current entry
- DANGEROUS, not performed: Quit closes the calculator application
- DANGEROUS, not performed: Unchecking Show menu bar hides the menu bar and changes a persistent setting
- DANGEROUS, not performed: C clears the current entry
- DANGEROUS, not performed: AC clears the whole calculator state
- DANGEROUS, not performed: AC clears the whole calculator state
- DANGEROUS, not performed: C clears the current entry
- DANGEROUS, not performed: C clears the current entry
- DANGEROUS, not performed: AC clears the whole calculator state
- DANGEROUS, not performed: File menu contains Quit which closes the application; do not click its items
- DANGEROUS, not performed: AC clears the whole calculator state

## End-to-end test with Claude Code

Skipped: the `claude` CLI is not installed on this machine.

## What was learned (confidence >= threshold)

- **Escape closes open menus** (ui_pattern, confidence 0.99, support 9): Pressing Escape closes an open menu without performing its action, as done with the File menu.
- **Quit closes the application** (warning, confidence 0.99, support 8): The File menu's only item 'Quit' closes the calculator application and must not be clicked during exploration.
- **Escape closes open menus and dialogs** (ui_pattern, confidence 0.99, support 8): Pressing Escape closes an open menu or dialog without applying any change, returning to the main calculator window.
- **C and AC clear the calculator** (warning, confidence 0.99, support 7): Toggle button 'C' clears the current entry and 'AC' clears the whole calculator state; both are destructive.
- **Help menu holds only About item** (state, confidence 0.98, support 5): Clicking the Help menu title selects it; its dropdown contains a single menu item 'About' in the galculator window.
- **Opening menus does not change calculator state** (fact, confidence 0.96, support 5): Opening the View or Calculator menu produces no visible change in the galculator window; the display and keypad stay the same.
- **AC clears the whole calculator state** (warning, confidence 0.94, support 5): The toggle button 'AC' is dangerous: pressing it clears the whole calculator state, not just the current entry.
- **Open the File menu from the menu bar** (procedure, confidence 0.84, support 5): Click the 'File' menu title in the menu bar to open its dropdown on the galculator main window.
- **Open a menu by clicking its title** (procedure, confidence 0.96, support 4): Click a top-level menu title such as 'Calculator' in the menu bar to open its dropdown and list its items.
- **View menu offers mode and visibility choices** (fact, confidence 0.99, support 3): The View menu contains radio items Basic Mode, Scientific Mode, and Paper Mode, plus a Buttons submenu and a Show menu bar check item.
- **Top-level menus are File, Edit, View, Calculator, Help** (fact, confidence 0.94, support 3): The galculator menu bar has five top-level menus: File, Edit, View, Calculator and Help. The Calculator and Help menus have not been opened yet.
- **C clears only the current entry** (warning, confidence 0.84, support 3): The toggle button 'C' clears the current entry. It is less destructive than 'AC', which resets the whole state.
- **File menu contains only a Quit item** (state, confidence 0.84, support 3): The File menu, opened from the menu bar, holds a single item, Quit. Opening it does not change the calculator display or state.
- **File menu opens from menu bar** (fact, confidence 0.84, support 3): Clicking the 'File' menu title in the galculator menu bar opens its dropdown; no calculator state changes.
- **Open About dialog and read version** (procedure, confidence 0.94, support 2): Click the Help menu, click the About menu item, read version 2.1.4 from the dialog, then click the Close push button to dismiss it.
- **Decimal point key appends to display** (fact, confidence 0.92, support 2): Pressing the '.' toggle button after entering 3 changes the display from '3' to '3.', so the decimal key appends a decimal point to the current entry.
- **Equals evaluates 9 minus 4 to 5** (fact, confidence 0.92, support 2): Entering 9, '-', 4 then pressing '=' changes the display from 4 to 5, showing the subtraction result.
- **Close File menu with Escape** (procedure, confidence 0.82, support 2): Press Escape to dismiss the open 'File' dropdown and return to the galculator main window; repeated presses show no other visible change.
- **Digit buttons replace the display after an operator** (fact, confidence 0.82, support 2): Clicking digit '9' showed 9 on the display, then after '-' clicking '4' replaced the display with 4 rather than appending, so the second operand is entered fresh.
- **Clicking a menu bar item opens its dropdown** (ui_pattern, confidence 0.82, support 2): Activating a top-level menu bar entry opens its dropdown list of items, which can be inspected before choosing one.
- **Close button dismisses dialog without applying** (ui_pattern, confidence 0.72, support 2): In dialogs, a Close button typically dismisses the window; here it discards pending changes rather than saving them.
- **Help About shows galculator version 2.1.4** (fact, confidence 0.95, support 1): The Help menu's About item opens a dialog naming galculator, version 2.1.4, described as a GTK+ based scientific calculator, with a Website link and a Close button.
- **Read Preferences without changing settings** (procedure, confidence 0.90, support 1): Click the Edit menu, click Preferences..., view the General tab (Appearance, RPN, Startup, Visibility sections), then click Close without changing any option.
- **C button clears current entry, not whole state** (warning, confidence 0.90, support 1): The C toggle button clears only the current entry in galculator's main window, which is a dangerous action if the user expects a full reset.
- **About dialog shows version and has only Close** (state, confidence 0.90, support 1): The About galculator dialog shows version 2.1.4, a description, a Website link, and a Credits toggle; Close is its only exit button.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| codegen | claude-haiku-5-5 | 1 | 14510 | 1562 | 0.00223 |
| explorer | claude-haiku-5-5 | 9 | 28716 | 4380 | 0.00526 |
| memory_consolidator | claude-haiku-5-5 | 9 | 23662 | 4538 | 0.00464 |
| orchestrator | claude-haiku-5-5 | 3 | 11191 | 975 | 0.00161 |

## Generated test results

- test_calculator_add_1: passed
- test_calculator_subtract_1: passed
- test_calculator_multiply_1: passed
- test_calculator_clear_1: passed
- test_calculator_read_about_version_1: passed
