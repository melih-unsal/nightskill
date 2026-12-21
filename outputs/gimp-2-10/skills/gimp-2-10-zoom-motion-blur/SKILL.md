---
name: gimp-2-10-zoom-motion-blur
description: Blurs the active layer radially toward a centre point like a zoom shot. Returns the visible text after applying. Works on GNU Image Manipulation Program; returns Visible text after the blur is applied.
---

# Gimp 2 10 Zoom Motion Blur

Blurs the active layer radially toward a centre point like a zoom shot. Returns the visible text after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_zoom_motion_blur` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: Visible text after the blur is applied

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Blur'
3. Click menu item 'Zoom Motion Blur...'
4. Click push button 'OK'
5. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
