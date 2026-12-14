---
name: gnumeric-read-chart-types
description: Open the chart wizard and return the list of available chart types, then cancel the wizard. Works on Gnumeric; returns Chart type names offered in step 1 of the chart wizard.
---

# Gnumeric Read Chart Types

Open the chart wizard and return the list of available chart types, then cancel the wizard.

Learned automatically by nightskill from Gnumeric (run `gnumeric-12142212-9987`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `gnumeric_read_chart_types` on the `nightskill-gnumeric` MCP server
(no arguments).
It returns: Chart type names offered in step 1 of the chart wizard

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click push button 'Chart...'
3. Read the result (items)
4. Click push button 'Cancel'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#929, L2#942.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Print sends the workbook to a printer outside the sandbox
