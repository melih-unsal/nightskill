---
name: gimp-2-10-flip-horizontal
description: Flips the open image horizontally via Image > Transform. Returns the window title, which gains an asterisk. Works on GNU Image Manipulation Program; returns The image window title.
---

# Gimp 2 10 Flip Horizontal

Flips the open image horizontally via Image > Transform. Returns the window title, which gains an asterisk.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10+gimp-2-10-12211545-24ab`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_flip_horizontal` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: The image window title

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Image'
3. Click menu 'Transform'
4. Click menu item 'Flip Horizontally'
5. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#88.
