---
name: gimp-2-10-bloom
description: Adds a soft glow to the bright areas of the open image's layer using the Bloom filter. Returns the window title, which gains an asterisk once the image is modified. Works on GNU Image Manipulation Program; returns window title of the edited image.
---

# Gimp 2 10 Bloom

Adds a soft glow to the bright areas of the open image's layer using the Bloom filter. Returns the window title, which gains an asterisk once the image is modified.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_bloom` on the `nightskill-gimp-2-10` MCP server
(`glow_strength`: Glow strength, e.g. 50; `glow_radius`: Glow radius, e.g. 10; `threshold`: Glow-area brightness threshold, e.g. 50; `softness`: Glow-area edge softness, e.g. 25).
It returns: window title of the edited image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Light and Shadow'
4. Click menu item 'Bloom...'
5. Type `{threshold}` into spin button 'Glow-area brightness threshold' (replacing its content)
6. Press `Tab`
7. Type `{softness}` into spin button 'Glow-area edge softness' (replacing its content)
8. Press `Tab`
9. Type `{glow_radius}` into spin button 'Glow radius' (replacing its content)
10. Press `Tab`
11. Type `{glow_strength}` into spin button 'Glow strength' (replacing its content)
12. Press `Tab`
13. Click push button 'OK'
14. Wait 2.0 s
15. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#12, L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
