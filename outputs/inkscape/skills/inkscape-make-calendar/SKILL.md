---
name: inkscape-make-calendar
description: Creates a calendar page for one month of a given year in the open Inkscape document, using the Render Calendar extension. Returns the calendar drawn on the page. Works on Inkscape; returns what the app shows after the last step.
---

# Inkscape Make Calendar

Creates a calendar page for one month of a given year in the open Inkscape document, using the Render Calendar extension. Returns the calendar drawn on the page.

An agent did this task once in Inkscape, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `inkscape_make_calendar` on the `nightskill-inkscape` MCP server
(`year`: four-digit year of the calendar (for example 2027); `month`: month number from 1 to 12, 0 for all months (for example 3)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'Extensions': open the Extensions menu to reach the calendar entry
2. Click menu 'Render': open the Render submenu that holds Calendar
3. Click menu item 'Calendar...': open the Calendar dialog
4. Type `{year}` into spin button 'Year (4 digits)' (replacing its content): set the calendar year
5. Type `{month}` into spin button 'Month (0 for all)' (replacing its content): set the calendar month
6. Click push button 'Apply': apply the settings so the calendar is drawn on the page
7. Click push button 'Close': close the dialog now that the calendar is drawn
8. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
