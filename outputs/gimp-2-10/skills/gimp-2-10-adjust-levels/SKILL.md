---
name: gimp-2-10-adjust-levels
description: Adjusts the levels (black point, gamma, white point, output range) of one channel of the open image. Returns the visible text after applying. Works on GNU Image Manipulation Program; returns visible text after the levels are applied.
---

# Gimp 2 10 Adjust Levels

Adjusts the levels (black point, gamma, white point, output range) of one channel of the open image. Returns the visible text after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_adjust_levels` on the `nightskill-gimp-2-10` MCP server
(`channel`: Channel to adjust; `low_input`: Low input level, e.g. 20; `gamma`: Gamma, e.g. 1.2; `high_input`: High input level, e.g. 235; `low_output`: Low output level, e.g. 0; `high_output`: High output level, e.g. 255).
It returns: visible text after the levels are applied

## Steps (what the tool does in the app)

1. Click menu 'Colors'
2. Click menu item 'Levels...'
3. Choose `{channel}` in combo box 'Value'
4. Type `{low_input}` into spin button 'Low Input' (replacing its content)
5. Press `Tab`
6. Type `{high_input}` into spin button 'High Input' (replacing its content)
7. Press `Tab`
8. Type `{gamma}` into spin button 'Gamma' (replacing its content)
9. Press `Tab`
10. Type `{low_output}` into spin button 'Low Output' (replacing its content)
11. Press `Tab`
12. Type `{high_output}` into spin button 'High Output' (replacing its content)
13. Press `Tab`
14. Click push button 'OK'
15. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
