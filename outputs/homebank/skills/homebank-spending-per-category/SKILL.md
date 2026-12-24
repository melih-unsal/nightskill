---
name: homebank-spending-per-category
description: Shows the spending per main category over a chosen date range, one row per main category with the biggest first. Returns the expense total for that range. Works on HomeBank; returns what the app shows after the last step.
---

# Homebank Spending Per Category

Shows the spending per main category over a chosen date range, one row per main category with the biggest first. Returns the expense total for that range.

An agent did this task once in HomeBank, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `homebank_spending_per_category` on the `nightskill-homebank` MCP server
(`range`: the date range to show, chosen from the Range list (for example All Date)).
It returns: what the app shows after the last step

**Destructive:** presses alt+F4. The MCP server marks it with `destructiveHint`, so clients may
ask before running it. Call it when the user asked for it.

## Plan (what the tool does in the app, in this order)

1. Click menu 'Reports': open the Reports menu to reach Statistics
2. Click menu item 'Statistics...': open the Statistics Report window
3. Choose `{range}` in combo box 'Range': set the date range to {range}
4. Choose `Expense` in combo box 'Type': set Type to Expense so only expense categories show
5. Click check box 'Sort by amount': tick Sort by amount so the biggest categories come first
6. Click push button 'Collapse all': collapse all so only the main categories remain, one row each
7. Read the result (rows)
8. Press `alt+F4`: leave the app as it was

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
