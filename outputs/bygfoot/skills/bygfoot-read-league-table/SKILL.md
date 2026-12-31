---
name: bygfoot-read-league-table
description: Opens the league table from the Figures menu and returns every team's rank, team, played, won, drawn, lost, goals and points. Works on Bygfoot Football Manager; returns The league table rows as JSON records keyed by the column headers (Team, PL, W, Dw, L, GF, GA, GD, PTS).
---

# Bygfoot Read League Table

Opens the league table from the Figures menu and returns every team's rank, team, played, won, drawn, lost, goals and points.

Learned automatically by nightskill from Bygfoot Football Manager (run `bygfoot-12310509-0397`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `bygfoot_read_league_table` on the `nightskill-bygfoot` MCP server
(no arguments).
It returns: The league table rows as JSON records keyed by the column headers (Team, PL, W, Dw, L, GF, GA, GD, PTS).

## Steps (what the tool does in the app)

1. Double click menu 'Figures'
2. Click menu item 'Tables'
3. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#3, L2#6, L2#2, L2#116, L2#947.
- Warning: DANGEROUS, not performed: Quit (Ctrl-Q) ends the session and is forbidden by the user rule
