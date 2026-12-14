---
name: gnumeric-read-function-list
description: Open the Function Selector dialog and return the names of the available spreadsheet functions with their descriptions, then close the dialog without inserting anything. Works on Gnumeric; returns Names of functions and descriptions listed in the Function Selector.
---

# Gnumeric Read Function List

Open the Function Selector dialog and return the names of the available spreadsheet functions with their descriptions, then close the dialog without inserting anything.

Learned automatically by nightskill from Gnumeric (run `gnumeric-12142212-9987`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `gnumeric_read_function_list` on the `nightskill-gnumeric` MCP server
(no arguments).
It returns: Names of functions and descriptions listed in the Function Selector

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click push button 'Function...'
3. Read the result (items)
4. Click push button 'Cancel'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#928.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Print sends the workbook to a printer outside the sandbox
