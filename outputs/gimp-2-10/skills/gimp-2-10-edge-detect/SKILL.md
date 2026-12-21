---
name: gimp-2-10-edge-detect
description: Detects edges in the open image with the Edge filter using a chosen algorithm. Returns the window title showing the image was modified. Works on GNU Image Manipulation Program; returns Window title of the edited image (with asterisk).
---

# Gimp 2 10 Edge Detect

Detects edges in the open image with the Edge filter using a chosen algorithm. Returns the window title showing the image was modified.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_edge_detect` on the `nightskill-gimp-2-10` MCP server
(`algorithm`: Edge detection algorithm; `edge_detection_amount`: Edge detection amount, e.g. 2.000).
It returns: Window title of the edited image (with asterisk).

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Filters'
3. Click menu 'Edge-Detect'
4. Click menu item 'Edge...'
5. Choose `{algorithm}` in combo box 'Sobel'
6. Type `{edge_detection_amount}` into spin button 'Edge detection amount' (replacing its content)
7. Press `Tab`
8. Click push button 'OK'
9. Wait 2.0 s
10. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661, L2#12.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
