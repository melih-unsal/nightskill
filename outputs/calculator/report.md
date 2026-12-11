# nightskill report: Galculator

- Run: `calculator-12111103-7ca8`  
- Generated: 2026-12-11T11:06:34+00:00  
- Run cost: $0.0317 (budget $0.03)  
- App graph: 15 screens, 86 actions (18 marked dangerous)

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `calculator_add` | first: string, second: string | Adds two numbers on the galculator Basic keypad and returns the sum shown on the display. Assumes the calculator is already cleared (use calculator_clear first or create the state in setup). Enter the first number digit by digit, press '+', enter the second number digit by digit, press '=', then read the display. |
| `calculator_subtract` | minuend: string, subtrahend: string | Subtracts the second number from the first on the galculator Basic keypad and returns the difference shown on the display. Enter minuend digits, press '-', enter subtrahend digits, press '=', then read the display. |
| `calculator_multiply` | first: string, second: string | Multiplies two numbers on the galculator Basic keypad and returns the product shown on the display. Enter first factor digits, press '*', enter second factor digits, press '=', then read the display. |
| `calculator_divide` | dividend: string, divisor: string | Divides the first number by the second on the galculator Basic keypad and returns the quotient shown on the display. Enter dividend digits, press '/', enter divisor digits, press '=', then read the display. |
| `calculator_clear` | - | Use to reset the galculator display to 0 before a new calculation. Presses AC, which clears the whole calculator state, and returns the display. |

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

- **Escape closes open menus** (ui_pattern, confidence 0.99, support 24): Pressing Escape closes an open menu without performing its action, as done with the File menu.
- **Escape closes open menus and dialogs** (ui_pattern, confidence 0.99, support 9): Pressing Escape closes an open menu or dialog without applying any change, returning to the main calculator window.
- **Quit closes the application** (warning, confidence 0.99, support 9): The File menu's only item 'Quit' closes the calculator application and must not be clicked during exploration.
- **AC clears the whole calculator state** (warning, confidence 0.99, support 8): The toggle button 'AC' is dangerous: pressing it clears the whole calculator state, not just the current entry.
- **C and AC clear the calculator** (warning, confidence 0.99, support 7): Toggle button 'C' clears the current entry and 'AC' clears the whole calculator state; both are destructive.
- **Opening menus does not change calculator state** (fact, confidence 0.98, support 6): Opening the View or Calculator menu produces no visible change in the galculator window; the display and keypad stay the same.
- **Calculator menu clicks show no visible change** (warning, confidence 0.93, support 6): Clicking the 'Calculator' menu repeatedly opens the galculator screen with no visible change; it does not reveal any new state or content in the trace.
- **Help menu holds only About item** (state, confidence 0.98, support 5): Clicking the Help menu title selects it; its dropdown contains a single menu item 'About' in the galculator window.
- **C clears only the current entry** (warning, confidence 0.89, support 5): The toggle button 'C' clears the current entry. It is less destructive than 'AC', which resets the whole state.
- **Open the File menu from the menu bar** (procedure, confidence 0.84, support 5): Click the 'File' menu title in the menu bar to open its dropdown on the galculator main window.
- **View menu offers mode and visibility choices** (fact, confidence 0.99, support 4): The View menu contains radio items Basic Mode, Scientific Mode, and Paper Mode, plus a Buttons submenu and a Show menu bar check item.
- **Open a menu by clicking its title** (procedure, confidence 0.96, support 4): Click a top-level menu title such as 'Calculator' in the menu bar to open its dropdown and list its items.
- **Escape closes open menus and dialogs** (ui_pattern, confidence 0.76, support 5): Escape commonly dismisses open menus and dialogs, but did not visibly change the main Tasks screen.
- **File menu opens from menu bar** (fact, confidence 0.86, support 4): Clicking the 'File' menu title in the galculator menu bar opens its dropdown; no calculator state changes.
- **Escape or Cancel closes dialogs without applying** (ui_pattern, confidence 0.86, support 4): In this app Escape and the Cancel or Close buttons dismiss dialogs and discard their pending action, returning focus to the editor window.
- **Multiplication and minus show no immediate change** (fact, confidence 0.82, support 4): Pressing '*' or '-' after an operand gives no visible display change until the next operand and '=' are entered.
- **View menu offers calculator layout mode choices** (state, confidence 0.94, support 3): The View menu contains radio items Basic Mode (checked), Scientific Mode, and Paper Mode, which switch the calculator layout. It also has a Buttons submenu and a Show menu bar check item.
- **Top-level menus are File, Edit, View, Calculator, Help** (fact, confidence 0.94, support 3): The galculator menu bar has five top-level menus: File, Edit, View, Calculator and Help. The Calculator and Help menus have not been opened yet.
- **Scientific mode reveals extended keypad and status line** (state, confidence 0.94, support 3): Selecting Scientific Mode from the View menu adds a DEC/HEX/OCT/BIN, DEG/RAD/GRAD, ALG/RPN/FORM status line and extended function keys, leaving the value at 0.
- **View menu opens without changing calculator** (fact, confidence 0.89, support 3): Clicking the View menu title opens its dropdown with no visible change to the calculator display or keypad.
- **Digit buttons replace the display after an operator** (fact, confidence 0.84, support 3): Clicking digit '9' showed 9 on the display, then after '-' clicking '4' replaced the display with 4 rather than appending, so the second operand is entered fresh.
- **Escape closes open menus** (ui_pattern, confidence 0.84, support 3): Pressing Escape closes an open menu dropdown, returning focus to the main window where grid keyboard input works.
- **File menu contains only a Quit item** (state, confidence 0.84, support 3): The File menu, opened from the menu bar, holds a single item, Quit. Opening it does not change the calculator display or state.
- **Ctrl+A selects existing text in a field** (ui_pattern, confidence 0.74, support 3): In a text input such as a Name Box, Ctrl+A selects all existing text so that subsequent typing replaces rather than appends it.
- **Open About dialog and read version** (procedure, confidence 0.94, support 2): Click the Help menu, click the About menu item, read version 2.1.4 from the dialog, then click the Close push button to dismiss it.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| codegen | claude-haiku-5-5 | 4 | 74955 | 6365 | 0.01068 |
| explorer | claude-haiku-5-5 | 22 | 67978 | 8794 | 0.01174 |
| memory_consolidator | claude-haiku-5-5 | 12 | 33279 | 6978 | 0.00682 |
| orchestrator | claude-haiku-5-5 | 4 | 17395 | 1404 | 0.00244 |

## Generated test results

- test_calculator_add_1: passed
- test_calculator_subtract_1: passed
- test_calculator_multiply_1: passed
- test_calculator_divide_1: passed
- test_calculator_clear_1: passed
