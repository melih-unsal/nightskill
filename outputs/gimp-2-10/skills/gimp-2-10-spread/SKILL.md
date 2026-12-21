---
name: gimp-2-10-spread
description: Spreads the layer's pixels randomly within horizontal and vertical radii. Returns the visible text after applying. Works on GNU Image Manipulation Program; returns visible text after applying the filter.
---

# Gimp 2 10 Spread

Spreads the layer's pixels randomly within horizontal and vertical radii. Returns the visible text after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_spread` on the `nightskill-gimp-2-10` MCP server
(`horizontal_spread`: Horizontal spread amount, e.g. 5; `vertical_spread`: Vertical spread amount, e.g. 5).
It returns: visible text after applying the filter

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Noise'
3. Click menu item 'Spread...'
4. Type `{horizontal_spread}` into spin button 'Horizontal spread amount' (replacing its content)
5. Press `Tab`
6. Type `{vertical_spread}` into spin button 'Vertical spread amount' (replacing its content)
7. Press `Tab`
8. Click push button 'OK'
9. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
