---
name: bygfoot-read-fixtures
description: Opens this week's fixtures (Figures > Fixtures (week)) and returns the fixtures and results shown for the current week and round, so use it to read the next match and results so far. Works on Bygfoot Football Manager; returns The visible text of the fixtures screen, with each competition, week and round.
---

# Bygfoot Read Fixtures

Opens this week's fixtures (Figures > Fixtures (week)) and returns the fixtures and results shown for the current week and round, so use it to read the next match and results so far.

Learned automatically by nightskill from Bygfoot Football Manager (run `bygfoot-12310509-0397`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `bygfoot_read_fixtures` on the `nightskill-bygfoot` MCP server
(no arguments).
It returns: The visible text of the fixtures screen, with each competition, week and round.

## Steps (what the tool does in the app)

1. Double click menu 'Figures'
2. Click menu item 'Fixtures (week)'
3. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#4, L2#39, L2#6.
- Warning: DANGEROUS, not performed: Quit (Ctrl-Q) ends the session and is forbidden by the user rule
