# nightskill report: Galculator

- Run: `calculator-12111103-7ca8`  
- Generated: 2026-12-11T15:08:24+00:00  
- Run cost: $0.0344 (budget $0.06)  
- App graph: 15 screens, 69 actions tried, 16 dangerous actions avoided  
- Not explored yet: 0 menus, tabs and buttons

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `calculator_add` | first: string, second: string | Add two numbers on the galculator main window and return the result shown on the display. Starts from a cleared display: press AC first is NOT used; the test starts from a fresh app whose display shows 0. Enters the first number digit by digit, '+', the second number digit by digit, '=', then reads the display. |
| `calculator_subtract` | minuend: string, subtrahend: string | Subtract the second number from the first on the galculator main window and return the result shown on the display. Use on a fresh app with display 0. |
| `calculator_multiply` | first: string, second: string | Multiply two numbers on the galculator main window and return the result shown on the display. Use on a fresh app with display 0. |
| `calculator_divide` | dividend: string, divisor: string | Divide the first number by the second on the galculator main window and return the quotient shown on the display. Use on a fresh app with display 0. |
| `calculator_clear` | - | Clear the galculator display by pressing AC, which resets the whole calculator state to 0. Destructive: it erases any current value. Returns the display after clearing. |

## Skipped or failed

Nothing was skipped.

Wanted but not built (not enough evidence yet):

- calculator_read_display: no standalone read-only tool without a preceding operation was verified separately beyond the text0 reads inside the arithmetic tools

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
- DANGEROUS, not performed: AC clears the whole calculator state
- DANGEROUS, not performed: C clears the current entry, not desired for backspace-based clearing

## End-to-end test with Claude Code

Skipped: the `claude` CLI is not installed on this machine.

## What was learned (confidence >= threshold)

- **Switch to Basic Mode via View menu** (procedure, confidence 0.80, support 1): Click the 'View' menu, then click radio menu item 'Basic Mode' to return the calculator to the basic layout; the display shows '0' afterward.
- **C and AC clear the calculator** (warning, confidence 0.99, support 8): Toggle button 'C' clears the current entry and 'AC' clears the whole calculator state; both are destructive.
- **View menu offers calculator layout mode choices** (state, confidence 0.94, support 3): The View menu contains radio items Basic Mode (checked), Scientific Mode, and Paper Mode, which switch the calculator layout. It also has a Buttons submenu and a Show menu bar check item.
- **Opening menus does not change calculator state** (ui_pattern, confidence 0.70, support 1): Clicking a menu title such as Calculator or Notation modes opens its dropdown without altering the displayed value.
- **Calculator main screen exposes all keys as toggle buttons** (fact, confidence 0.80, support 1): Digits, operators, '=' and clear keys are all exposed as toggle buttons on the galculator main window, and the display starts at 0.
- **Keypad layout of galculator main window** (fact, confidence 0.80, support 1): The main window keypad has digits 0-9, operators + - * / sqrt %, '=', '<-' backspace, 'C' and 'AC' clear buttons, and MS memory store.
- **Calculator menu opening and Escape show no change** (fact, confidence 0.80, support 1): Opening the Calculator menu and pressing Escape produced no visible change on the calculator.
- **Preferences dialog configures galculator appearance and behavior** (state, confidence 0.80, support 1): The 'galculator Preferences' dialog, opened from the Preferences menu item, holds tabs for display colors, fonts, buttons, constants, functions, numbers, and general settings. Its Close button discards changes.
- **Close Preferences without applying changes** (procedure, confidence 0.90, support 1): Click push button 'Close' on the galculator Preferences dialog to leave it without applying changes; the main calculator window is then shown.
- **Display starts at zero before arithmetic tests** (fact, confidence 0.70, support 1): At the start of this run the galculator display shows 0 and no subtraction, multiplication or division has been performed yet.
- **Opening menus does not change calculator state** (fact, confidence 0.98, support 6): Opening the View or Calculator menu produces no visible change in the galculator window; the display and keypad stay the same.
- **Equals shows the arithmetic result** (fact, confidence 0.90, support 1): Pressing the '=' toggle button replaces the display with the arithmetic result, such as 28 after 21 + 7.
- **Help About changes no calculator state** (fact, confidence 0.90, support 1): Opening Help > About is informational only and does not change any calculator state.
- **AC clears the whole calculator state** (warning, confidence 0.99, support 8): The toggle button 'AC' is dangerous: pressing it clears the whole calculator state, not just the current entry.
- **Opening menus leaves calculator state intact** (state, confidence 0.80, support 1): Opening and closing the File menu does not alter the calculator display or its value; the log shows no visible change in any of these steps.
- **Basic Mode is the active calculator mode** (fact, confidence 0.80, support 1): In the View menu, the radio item Basic Mode is shown checked, indicating the calculator currently runs in Basic Mode.
- **Add two numbers on the calculator** (procedure, confidence 0.90, support 1): Click each digit of the first number, click '+', click each digit of the second number, click '=', then read the result from the display.
- **View menu opens without changing calculator** (fact, confidence 0.89, support 3): Clicking the View menu title opens its dropdown with no visible change to the calculator display or keypad.
- **Calculator keypad includes sqrt and percent** (fact, confidence 0.70, support 1): The galculator main window exposes toggle buttons '<-', 'C', 'AC', '%', 'sqrt', '=' and digit '2' among its actionable elements.
- **Read About dialog then close it** (procedure, confidence 0.90, support 1): To view app info, open Help menu, click About, read the version and description, then click the Close button to return to the main calculator window.
- **Top-level menus on galculator window** (fact, confidence 0.90, support 1): The galculator window exposes menus File, Edit, View, Calculator and Help in the menu bar.
- **Open Preferences dialog from the Edit menu** (procedure, confidence 0.75, support 1): Open the Edit menu, click the 'Preferences...' menu item, and the 'galculator Preferences' window appears on the Display tab. Select page tabs such as 'General' to change sections.
- **AC and C are dangerous during this task** (warning, confidence 0.90, support 1): Toggle buttons 'AC' (clears whole calculator state) and 'C' (clears current entry) must not be pressed during the layout-switching task; they erase the displayed value.
- **Divide two numbers using the basic keypad** (procedure, confidence 0.92, support 2): Click the digit toggle buttons of the dividend, then '/', then the digit buttons of the divisor, then '='; the display shows the quotient (8, '/', 2, '=' shows 4).
- **Open View menu from the menu bar** (procedure, confidence 0.80, support 1): Click the menu 'View' in the menu bar to open its items; the menu opens without changing any calculator state.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| orchestrator | claude-haiku-5-5 | 4 | 17395 | 1404 | 0.00244 |
| codegen | claude-haiku-5-5 | 5 | 93943 | 7964 | 0.01338 |
| explorer | claude-haiku-5-5 | 22 | 67978 | 8794 | 0.01174 |
| memory_consolidator | claude-haiku-5-5 | 12 | 33279 | 6978 | 0.00682 |

## Generated test results

- test_calculator_add_1: passed
- test_calculator_add_2: passed
- test_calculator_subtract_1: passed
- test_calculator_multiply_1: passed
- test_calculator_divide_1: passed
- test_calculator_clear_1: passed
