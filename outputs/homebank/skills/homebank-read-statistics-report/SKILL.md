---
name: homebank-read-statistics-report
description: Open the Statistics Report from the Reports menu and return its fields (date range, period, totals for expense, income and total). Closes the report afterwards. Works on HomeBank; returns JSON record of the labeled fields of the Statistics Report.
---

# Homebank Read Statistics Report

Open the Statistics Report from the Reports menu and return its fields (date range, period, totals for expense, income and total). Closes the report afterwards.

Learned automatically by nightskill from HomeBank (run `homebank-12142221-fa80`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `homebank_read_statistics_report` on the `nightskill-homebank` MCP server
(no arguments).
It returns: JSON record of the labeled fields of the Statistics Report

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Reports'
3. Click menu item 'Statistics...'
4. Read the result (fields)
5. Press `Escape`

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#1064, L2#1011, L2#1045.
- Warning: DANGEROUS, not performed: Donate opens an external page outside the sandbox
- Warning: DANGEROUS, not performed: Save writes the sample file to disk; not needed for exploration
