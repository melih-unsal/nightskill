---
name: gimp-2-10-selective-gaussian-blur
description: Blurs the active layer while preserving edges, using a radius and a maximum colour delta. Returns the visible text after applying. Works on GNU Image Manipulation Program; returns Visible text after the blur is applied.
---

# Gimp 2 10 Selective Gaussian Blur

Blurs the active layer while preserving edges, using a radius and a maximum colour delta. Returns the visible text after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_selective_gaussian_blur` on the `nightskill-gimp-2-10` MCP server
(`radius`: Blur radius, e.g. 5; `max_delta`: Maximum delta, e.g. 0.2).
It returns: Visible text after the blur is applied

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Blur'
3. Click menu item 'Selective Gaussian Blur...'
4. Type `{radius}` into spin button 'Radius of square pixel region, (width and height will be rad' (replacing its content)
5. Press `Tab`
6. Type `{max_delta}` into spin button 'Maximum delta' (replacing its content)
7. Press `Tab`
8. Click push button 'OK'
9. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
