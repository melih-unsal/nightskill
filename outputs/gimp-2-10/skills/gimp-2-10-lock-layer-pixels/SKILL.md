---
name: gimp-2-10-lock-layer-pixels
description: Turns the pixel lock of the active layer on or off. Returns whether the lock is on. Works on GNU Image Manipulation Program; returns checked when the pixel lock is on.
---

# Gimp 2 10 Lock Layer Pixels

Turns the pixel lock of the active layer on or off. Returns whether the lock is on.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_lock_layer_pixels` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: checked when the pixel lock is on

## Steps (what the tool does in the app)

1. Turn toggle button 'Lock pixels' on (click it unless it is on already)
2. Read the result (state of toggle button 'Lock pixels')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
