---
name: gnumeric-new-workbook
description: Create a new workbook with the New toolbar button and return the window title of the new workbook. Works on Gnumeric; returns Window title of the new workbook.
---

# Gnumeric New Workbook

Create a new workbook with the New toolbar button and return the window title of the new workbook.

Learned automatically by nightskill from Gnumeric (run `gnumeric-12142212-9987`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `gnumeric_new_workbook` on the `nightskill-gnumeric` MCP server
(no arguments).
It returns: Window title of the new workbook

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click push button 'New'
3. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#912.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Print sends the workbook to a printer outside the sandbox
