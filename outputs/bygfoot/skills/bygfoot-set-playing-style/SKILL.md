---
name: bygfoot-set-playing-style
description: Sets the playing style of our own team by its name: All Out Defend, Defend, Balanced, Attack or All Out Attack. Returns the visible text after the style was chosen. Works on Bygfoot Football Manager; returns The visible text after the style was chosen.
---

# Bygfoot Set Playing Style

Sets the playing style of our own team by its name: All Out Defend, Defend, Balanced, Attack or All Out Attack. Returns the visible text after the style was chosen.

Learned automatically by nightskill from Bygfoot Football Manager (run `bygfoot-12310509-0397`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `bygfoot_set_playing_style` on the `nightskill-bygfoot` MCP server
(`style`: the playing style to choose).
It returns: The visible text after the style was chosen.

## Steps (what the tool does in the app)

1. Double click menu 'Team'
2. Click menu 'Playing style'
3. Click radio menu item '{style}'
4. Read the result (state of radio menu item '{style}')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#14, L2#15, L2#16, L2#17.
- Warning: DANGEROUS, not performed: Quit (Ctrl-Q) ends the session and is forbidden by the user rule
