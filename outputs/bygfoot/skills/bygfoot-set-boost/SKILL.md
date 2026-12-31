---
name: bygfoot-set-boost
description: Sets the boost of your own team to On, Off or Anti through the Team menu. Returns 'checked' when the boost radio menu item is checked after the choice, 'unchecked' otherwise. Works on Bygfoot Football Manager; returns 'checked' when the chosen boost radio menu item is checked, 'unchecked' otherwise.
---

# Bygfoot Set Boost

Sets the boost of your own team to On, Off or Anti through the Team menu. Returns 'checked' when the boost radio menu item is checked after the choice, 'unchecked' otherwise.

Learned automatically by nightskill from Bygfoot Football Manager (run `bygfoot-12310509-0397`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `bygfoot_set_boost` on the `nightskill-bygfoot` MCP server
(`boost`: the boost to set: On, Off or Anti).
It returns: 'checked' when the chosen boost radio menu item is checked, 'unchecked' otherwise

## Steps (what the tool does in the app)

1. Double click menu 'Team'
2. Click menu 'Boost'
3. Turn radio menu item '{boost}' on (click it unless it is on already)
4. Read the result (state of radio menu item '{boost}')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#416, L2#731, L2#2.
- Warning: DANGEROUS, not performed: Quit (Ctrl-Q) ends the session and is forbidden by the user rule
