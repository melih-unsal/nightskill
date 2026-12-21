---
name: gimp-2-10-neon
description: Adds a neon glow edge effect to the layer. Returns the visible text after applying. Works on GNU Image Manipulation Program; returns visible text after applying the filter.
---

# Gimp 2 10 Neon

Adds a neon glow edge effect to the layer. Returns the visible text after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_neon` on the `nightskill-gimp-2-10` MCP server
(`radius`: Radius in pixels, e.g. 5.000; `strength`: Strength, e.g. 0.500).
It returns: visible text after applying the filter

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Edge-Detect'
3. Click menu item 'Neon...'
4. Type `{radius}` into spin button 'Radius of effect (in pixels)' (replacing its content)
5. Press `Tab`
6. Type `{strength}` into spin button 'Strength of Effect' (replacing its content)
7. Press `Tab`
8. Click push button 'OK'
9. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
