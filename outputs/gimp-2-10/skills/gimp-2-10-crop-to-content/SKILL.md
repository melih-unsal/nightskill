---
name: gimp-2-10-crop-to-content
description: Crops the open image to its content via Image > Crop to Content. Returns the window title with the image size. Works on GNU Image Manipulation Program; returns Window title with the image size.
---

# Gimp 2 10 Crop To Content

Crops the open image to its content via Image > Crop to Content. Returns the window title with the image size.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12201158-2928`, 2026-12-20).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_crop_to_content` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: Window title with the image size

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Image'
3. Click menu item 'Crop to Content'
4. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#88, L2#83.
- Warning: DANGEROUS, not performed: Quit closes the application
- Warning: DANGEROUS, not performed: Send by Email sends content outside the sandbox
- Warning: DANGEROUS, not performed: Read Online opens an external browser page outside the sandbox
