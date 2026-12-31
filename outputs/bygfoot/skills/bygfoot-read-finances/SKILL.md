---
name: bygfoot-read-finances
description: Opens the club finances (FinStad > Show finances) and returns the income and expenses table as text. Works on Bygfoot Football Manager; returns The visible text of the finances table: income and expenses of the club.
---

# Bygfoot Read Finances

Opens the club finances (FinStad > Show finances) and returns the income and expenses table as text.

Learned automatically by nightskill from Bygfoot Football Manager (run `bygfoot-12310509-0397`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `bygfoot_read_finances` on the `nightskill-bygfoot` MCP server
(no arguments).
It returns: The visible text of the finances table: income and expenses of the club.

## Steps (what the tool does in the app)

1. Click menu 'FinStad'
2. Click menu item 'Show finances'
3. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#11.
- Warning: DANGEROUS, not performed: Quit (Ctrl-Q) ends the session and is forbidden by the user rule
