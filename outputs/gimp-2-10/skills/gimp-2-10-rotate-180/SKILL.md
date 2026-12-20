---
name: gimp-2-10-rotate-180
description: Rotates the open image 180 degrees via Image > Transform. Returns the window title, which gains an asterisk. Works on GNU Image Manipulation Program; returns Window title of the image.
---

# Gimp 2 10 Rotate 180

Rotates the open image 180 degrees via Image > Transform. Returns the window title, which gains an asterisk.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12201158-2928`, 2026-12-20).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_rotate_180` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: Window title of the image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Image'
3. Click menu 'Transform'
4. Click menu item 'Rotate 180°'
5. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#88.
- Warning: DANGEROUS, not performed: Quit closes the application
- Warning: DANGEROUS, not performed: Send by Email sends content outside the sandbox
- Warning: DANGEROUS, not performed: Read Online opens an external browser page outside the sandbox
