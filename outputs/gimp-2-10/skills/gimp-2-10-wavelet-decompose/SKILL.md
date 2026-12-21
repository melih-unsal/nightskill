---
name: gimp-2-10-wavelet-decompose
description: Splits the image into wavelet scale layers. Returns the window title with the layer count. Works on GNU Image Manipulation Program; returns Window title with layer count.
---

# Gimp 2 10 Wavelet Decompose

Splits the image into wavelet scale layers. Returns the window title with the layer count.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_wavelet_decompose` on the `nightskill-gimp-2-10` MCP server
(`scales`: Number of scales).
It returns: Window title with layer count

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Enhance'
3. Click menu item 'Wavelet-decompose...'
4. Type `{scales}` into spin button 'Scales' (replacing its content)
5. Press `Tab`
6. Click push button 'OK'
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
