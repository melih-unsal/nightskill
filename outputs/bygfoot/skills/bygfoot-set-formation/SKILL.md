---
name: bygfoot-set-formation
description: Sets the formation of our own team by its number, such as 442, 433 or 532 (the digits must sum to 10). Returns the squad list, where each player's CPos shows the position the new formation gives. Works on Bygfoot Football Manager; returns The squad table as JSON records keyed by its column headers, with each player's current CPos, which changes with the formation.
---

# Bygfoot Set Formation

Sets the formation of our own team by its number, such as 442, 433 or 532 (the digits must sum to 10). Returns the squad list, where each player's CPos shows the position the new formation gives.

Learned automatically by nightskill from Bygfoot Football Manager (run `bygfoot-12310509-0397`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `bygfoot_set_formation` on the `nightskill-bygfoot` MCP server
(`formation`: the formation as three digits that sum to 10, for example 433, 442 or 532).
It returns: The squad table as JSON records keyed by its column headers, with each player's current CPos, which changes with the formation.

## Steps (what the tool does in the app)

1. Double click menu 'Team'
2. Click menu item 'Enter custom structure'
3. Type `{formation}` into spin button 'Structure' (replacing its content)
4. Click push button 'OK'
5. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#9, L2#17, L2#24, L2#48, L2#51.
- Warning: DANGEROUS, not performed: Quit (Ctrl-Q) ends the session and is forbidden by the user rule
