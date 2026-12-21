---
name: gimp-2-10-lock-layer-position
description: Turns the position and size lock of the active layer on. Returns whether the lock is on. Works on GNU Image Manipulation Program; returns checked when the lock is on.
---

# Gimp 2 10 Lock Layer Position

Turns the position and size lock of the active layer on. Returns whether the lock is on.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10+gimp-2-10-12211545-24ab`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_lock_layer_position` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: checked when the lock is on

## Steps (what the tool does in the app)

1. Turn toggle button 'Lock position and size' on (click it unless it is on already)
2. Read the result (state of toggle button 'Lock position and size')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
