---
name: gimp-2-10-add-sparkle
description: Adds star-like sparkles to bright points of the open image. Returns the window title after applying. Works on GNU Image Manipulation Program; returns Window title of the edited image.
---

# Gimp 2 10 Add Sparkle

Adds star-like sparkles to bright points of the open image. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_add_sparkle` on the `nightskill-gimp-2-10` MCP server
(`spike_points`: Number of spikes, e.g. 4; `spike_length`: Spike length, e.g. 20; `flare_intensity`: Flare intensity, e.g. 0.50).
It returns: Window title of the edited image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Light and Shadow'
4. Click menu item 'Sparkle...'
5. Type `{spike_points}` into spin button 'Spike points' (replacing its content)
6. Press `Tab`
7. Type `{spike_length}` into spin button 'Spike length' (replacing its content)
8. Press `Tab`
9. Type `{flare_intensity}` into spin button 'Flare intensity' (replacing its content)
10. Press `Tab`
11. Click push button 'OK'
12. Wait 3.0 s
13. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
