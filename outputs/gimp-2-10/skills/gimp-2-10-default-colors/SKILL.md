---
name: gimp-2-10-default-colors
description: Reset the foreground and background colors to black and white. Returns the visible status text. Works on GNU Image Manipulation Program; returns visible text of the window after reset.
---

# Gimp 2 10 Default Colors

Reset the foreground and background colors to black and white. Returns the visible status text.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10+gimp-2-10-12211545-24ab`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_default_colors` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: visible text of the window after reset

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Tools'
3. Click menu item 'Default Colors'
4. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
