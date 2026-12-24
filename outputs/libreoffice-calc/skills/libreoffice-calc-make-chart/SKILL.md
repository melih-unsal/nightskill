---
name: libreoffice-calc-make-chart
description: Makes a pie chart from a range of cells in the current sheet, with a title set on the Chart Elements page, and returns to the sheet with the chart inserted. Works on LibreOffice Calc; returns what the app shows after the last step.
---

# Libreoffice Calc Make Chart

Makes a pie chart from a range of cells in the current sheet, with a title set on the Chart Elements page, and returns to the sheet with the chart inserted.

An agent did this task once in LibreOffice Calc, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `libreoffice_calc_make_chart` on the `nightskill-libreoffice-calc` MCP server
(`range`: the cell range that holds the data, with labels in the first row and column (for example A1:B5); `title`: the chart title (for example Spending)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click table cell '{range}': select the data range so the chart data range is prefilled
2. Click menu 'Insert': open the Insert menu to reach Chart
3. Click menu item 'Chart...': open the Chart Type dialog
4. Click table row 'Pie': select the Pie chart type
5. Click push button 'Next >': go to the Data Range page
6. Click push button 'Next >': go to the Data Series page, range already in place
7. Click push button 'Next >': go to the Chart Elements page where the title is set
8. Type `{title}` into text 'Title' (replacing its content): type the chart title
9. Click push button 'Finish': finish the chart with the title
10. Press `Escape`: leave the chart edit mode state after insert
11. Press `Escape`: second Escape returns to the sheet
12. Read the result (fields)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### libreoffice_calc_write_table -> libreoffice_calc_make_chart

1. `libreoffice_calc_write_table` (Writes a table of tab-separated columns and newline-separated rows into the active sheet, startin...): leaves the app ready for `libreoffice_calc_make_chart`.
2. `libreoffice_calc_make_chart` (Makes a pie chart from a range of cells in the current sheet, with a title set on the Chart Eleme...): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
libreoffice_calc_write_table(start_cell="A1", table_text="Category\tAmount\nFood\t120.50\nCar\t450\nRent\t80\nBooks\t30.25")
libreoffice_calc_make_chart(range="A1:B5", title="Spending")
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
