# nightskill report: Galculator

- Run: `calculator-12141456-e63f`  
- Generated: 2026-12-14T15:05:32+00:00  
- Run cost: $0.1591 (budget $0.50)  
- App graph: 31 screens, 144 actions tried, 2 dangerous actions avoided  
- Not explored yet: 0 menus, tabs and buttons

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `calculator_add` | a: integer, b: integer | Add two non-negative integers on the calculator and return the result shown on the display. |
| `calculator_subtract` | a: integer, b: integer | Subtract the second non-negative integer from the first and return the result shown on the display. |
| `calculator_multiply` | a: integer, b: integer | Multiply two non-negative integers and return the product shown on the display. |
| `calculator_divide` | a: integer, b: integer | Divide the first non-negative integer by the second and return the quotient shown on the display. |
| `calculator_square_root` | a: integer | Compute the square root of a non-negative integer and return the result shown on the display. |
| `calculator_percent` | a: integer | Compute the % function applied to a number and return the display. |
| `calculator_get_version` | - | Open Help > About and return the galculator version text, then close the dialog. |
| `calculator_cosine` | a: integer | Compute the cosine of a non-negative integer (angle in the current angle unit) in Scientific Mode and return the display value. |
| `calculator_sine` | a: integer | Compute the sine of a non-negative integer (angle in the current angle unit) in Scientific Mode and return the display value. |
| `calculator_factorial` | a: integer | Compute the factorial (n!) of a non-negative integer in Scientific Mode and return the display value. |
| `calculator_square` | a: integer | Square a non-negative integer using x^2 in Scientific Mode and return the display value. |
| `calculator_clear` | - | Clear the calculator display and reset it to 0. Returns the display value after clearing. |

## Skipped or failed

- `calculator_switch_view_mode`: its test expects only 'DEC' in all the visible text, which is there whatever the tool did: expect a longer, specific result
- `calculator_insert_pi`: its test expects '3.14159265359', the label of a control the tool clicks, which is shown whatever the tool did: expect a value that depends on the tool's input or on data the test setup created

Dangerous actions seen and avoided:

- Quit ends the session
- Delete removes a constant permanently

## End-to-end test with Claude Code

Status: **passed**. Task: Use the nightskill-calculator MCP tools to do this: Add two non-negative integers on the calculator and return the result shown on the display. Arguments: {"a": 7, "b": 5}. Reply with the result only.
Expected `12`, answer: '12'

## What was learned (confidence >= threshold)

- **File menu Quit ends the session** (warning, confidence 0.95, support 1): The File menu contains only Quit, which closes the galculator application and ends the session. Avoid clicking it unless exiting is intended.
- **Calculator menu holds three submenus** (fact, confidence 0.90, support 1): The Calculator menu contains the submenus Number bases, Angle units and Notation modes, with Notation modes offering Algebraic, Reverse Polish (RPN) and Formula Entry.
- **Open Notation modes from the Calculator menu** (procedure, confidence 0.90, support 1): Click the Calculator menu, then the Notation modes submenu to list Algebraic, Reverse Polish (RPN) and Formula Entry; press Escape to close.
- **Number bases submenu offers four radio options** (fact, confidence 0.90, support 1): The Number bases submenu lists Decimal, Hexadecimal, Octal and Binary as radio options under the Calculator menu.
- **Switch view mode through the View menu** (procedure, confidence 0.90, support 1): Open the View menu, then click the radio item Basic Mode, Scientific Mode or Paper Mode to change the calculator layout.
- **Escape closes open menus and submenus** (ui_pattern, confidence 0.90, support 1): Pressing Escape closes open menus such as Notation modes, About, and the constants and fun menus, returning to the main galculator window.
- **Subtraction on keypad gives correct result** (fact, confidence 0.90, support 1): Pressing 9, '-', 4, then '=' shows 5 in the display, confirming subtraction works on the galculator keypad.
- **Multiply two numbers on Basic keypad** (procedure, confidence 0.90, support 1): Select View > Basic Mode, press C, enter first number, press *, enter second number, press =; the display shows the product (6 * 3 shows 18).
- **Edit menu contains clipboard and Preferences items** (fact, confidence 0.90, support 1): The Edit menu holds Cut, Copy and Paste and Append to Display Value, plus Preferences, which has Display, Buttons, Constants and Numbers tabs.
- **Compute binary operation via keypad clicks** (procedure, confidence 0.90, support 1): Click C, then digit buttons for a, operator, digit buttons for b, then '='; the display shows the result, e.g. 9 - 4 = 5.
- **Display starts at zero and shows entered digits** (fact, confidence 0.90, support 1): The galculator display starts at 0; pressing digit buttons replaces it with the typed digit, e.g. 0 to 7 or 0 to 5.
- **Constant and function buttons open popup menus** (fact, confidence 0.90, support 1): The con toggle opens pi and e entries, fun opens abs, sign and cot function entries, and M+ or MS open memory popups listing 0.000000 or save here.
- **Preferences dialog has six tabs** (fact, confidence 0.90, support 1): galculator Preferences (opened from Edit > Preferences...) has page tabs Display, Buttons, Constants, Functions, Numbers and General, with built-in constants pi and e and functions abs, sign and cot.
- **Switch between Basic and Scientific modes** (procedure, confidence 0.90, support 1): Click menu View, then click radio menu item Scientific Mode or Basic Mode to change the calculator mode.
- **Scientific Mode adds function and constant buttons** (state, confidence 0.90, support 1): Switching View > Scientific Mode adds sin, cos, tan, log, x^2, x^y, n!, EE, con and fun toggle buttons to the keypad.
- **Help About shows version 2.1.4** (fact, confidence 0.90, support 1): Help > About opens a dialog showing galculator version 2.1.4, described as a GTK+ based scientific calculator, with Credits and Close buttons.
- **Preferences 'Delete' permanently removes constants** (warning, confidence 0.90, support 1): In Preferences > Constants, push button 'Delete' removes a constant permanently. Do not press 'Clear' there either; avoid both unless intended.
- **Number entry shows digits on the display** (fact, confidence 0.85, support 1): Digit toggle buttons update the display from 0 (e.g. '9' replaces '0'), and typing 1 . 0 shows 1.0 on the display.
- **Scientific Mode shows status line of settings** (fact, confidence 0.85, support 1): In Scientific Mode the display shows a status line DEC HEX OCT BIN DEG RAD GRAD ALG RPN FORM reflecting the selected base, angle unit and notation.
- **Preferences dialog configures appearance and module visibility** (state, confidence 0.85, support 1): The galculator Preferences dialog has a Display tab with appearance colors, fonts and checkboxes showing or hiding modules such as Number base units and Notation, closed by push button 'Close'.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| codegen | claude-sonnet-5-5 | 4 | 31830 | 4159 | 0.11438 |
| explorer | claude-haiku-5-5 | 65 | 186786 | 25647 | 0.03432 |
| memory_consolidator | claude-haiku-5-5 | 7 | 49107 | 5818 | 0.00782 |
| orchestrator | claude-haiku-5-5 | 4 | 16689 | 1832 | 0.00258 |

## Generated test results

- test_calculator_add_1: passed
- test_calculator_subtract_1: passed
- test_calculator_multiply_1: passed
- test_calculator_divide_1: passed
- test_calculator_clear_1: passed
- test_calculator_square_root_1: passed
- test_calculator_percent_1: passed
- test_calculator_get_version_1: passed
- test_calculator_cosine_1: passed
- test_calculator_sine_1: passed
- test_calculator_factorial_1: passed
- test_calculator_square_1: passed
