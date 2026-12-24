---
name: libreoffice-calc-set-page-orientation
description: Sets the pages of the sheet to Landscape or Portrait: with Landscape a table and the chart beside it fit on one page of a PDF. Returns the page settings. Works on LibreOffice Calc; returns what the app shows after the last step.
---

# Libreoffice Calc Set Page Orientation

Sets the pages of the sheet to Landscape or Portrait: with Landscape a table and the chart beside it fit on one page of a PDF. Returns the page settings.

An agent did this task once in LibreOffice Calc, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `libreoffice_calc_set_page_orientation` on the `nightskill-libreoffice-calc` MCP server
(`orientation`: Landscape or Portrait (for example Landscape)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'Format': open the Format menu
2. Click menu item 'Page Style...': open the page style
3. Click page tab 'Page': the tab with the paper
4. Click radio button '{orientation}': the orientation
5. Click push button 'OK': apply it
6. Click menu 'Format': open the menu again
7. Click menu item 'Page Style...': look at the page style
8. Read the result (fields)
9. Click push button 'Cancel': leave the app as it was

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### libreoffice_calc_write_table -> libreoffice_calc_set_page_orientation

1. `libreoffice_calc_write_table` (Writes a table of tab-separated columns and newline-separated rows into the active sheet, startin...): leaves the app ready for `libreoffice_calc_set_page_orientation`.
2. `libreoffice_calc_set_page_orientation` (Sets the pages of the sheet to Landscape or Portrait: with Landscape a table and the chart beside...): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
libreoffice_calc_write_table(start_cell="A1", table_text="Category\tAmount\nFood\t120.50\nCar\t450\nRent\t80\nBooks\t30.25")
libreoffice_calc_set_page_orientation(orientation="Landscape")
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
