---
name: gimp-2-10-convert-grayscale
description: Converts the open image to Grayscale mode. Returns the image window title, which shows the Grayscale mode. Works on GNU Image Manipulation Program; returns window title with the image mode, e.g. Grayscale 8-bit.
---

# Gimp 2 10 Convert Grayscale

Converts the open image to Grayscale mode. Returns the image window title, which shows the Grayscale mode.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12201158-2928`, 2026-12-20).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_convert_grayscale` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: window title with the image mode, e.g. Grayscale 8-bit

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Image'
3. Click menu 'Mode'
4. Click check menu item 'Grayscale'
5. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#43, L2#39, L2#88.
- Warning: DANGEROUS, not performed: Quit closes the application
- Warning: DANGEROUS, not performed: Send by Email sends content outside the sandbox
- Warning: DANGEROUS, not performed: Read Online opens an external browser page outside the sandbox
