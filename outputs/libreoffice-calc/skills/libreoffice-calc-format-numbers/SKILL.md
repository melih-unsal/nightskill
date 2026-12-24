---
name: libreoffice-calc-format-numbers
description: Applies a typed number format code to a chosen cell range in the spreadsheet via the Format Cells dialog, and returns the range with the new format shown in its cells. Works on LibreOffice Calc; returns what the app shows after the last step.
---

# Libreoffice Calc Format Numbers

Applies a typed number format code to a chosen cell range in the spreadsheet via the Format Cells dialog, and returns the range with the new format shown in its cells.

An agent did this task once in LibreOffice Calc, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `libreoffice_calc_format_numbers` on the `nightskill-libreoffice-calc` MCP server
(`range`: the cell range to format, such as B2:B5 (for example B2:B5); `format_code`: the number format code to apply (for example #,##0.00 [$€-407])).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click table cell '{range}': select the range to format
2. Click menu 'Format': open the Format menu to reach Cells
3. Click menu item 'Cells...': open the Format Cells dialog
4. Type `{format_code}` into text 'Format Code' (replacing its content): enter the format code in the Format Code field
5. Click push button 'Adds the number format code that you entered to the user-defined category.': add the code to the user-defined list so it is applied
6. Click push button 'OK': confirm and apply the format to the range
7. Read the result (fields)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### libreoffice_calc_write_table -> libreoffice_calc_format_numbers

1. `libreoffice_calc_write_table` (Writes a table of tab-separated columns and newline-separated rows into the active sheet, startin...): leaves the app ready for `libreoffice_calc_format_numbers`.
2. `libreoffice_calc_format_numbers` (Applies a typed number format code to a chosen cell range in the spreadsheet via the Format Cells...): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
libreoffice_calc_write_table(start_cell="A1", table_text="Category\tAmount\nFood\t120.50\nCar\t45\nRent\t800\nBooks\t30.25")
libreoffice_calc_format_numbers(range="B2:B5", format_code="#,##0.00 [$\u20ac-407]")  # shows "Sum: 995.75 \u20ac"
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
