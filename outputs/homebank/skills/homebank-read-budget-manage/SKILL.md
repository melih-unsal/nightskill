---
name: homebank-read-budget-manage
description: Open Manage Budget from Manage > Budget... and return the category budget rows (Expense/Income categories). Closes it afterwards. Works on HomeBank; returns names of the category rows shown in Manage Budget.
---

# Homebank Read Budget Manage

Open Manage Budget from Manage > Budget... and return the category budget rows (Expense/Income categories). Closes it afterwards.

Learned automatically by nightskill from HomeBank (run `homebank-12142221-fa80`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `homebank_read_budget_manage` on the `nightskill-homebank` MCP server
(no arguments).
It returns: names of the category rows shown in Manage Budget

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Manage'
3. Click menu item 'Budget...'
4. Read the result (items)
5. Press `Escape`

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1059.
- Warning: DANGEROUS, not performed: Donate opens an external page outside the sandbox
- Warning: DANGEROUS, not performed: Save writes the sample file to disk; not needed for exploration
