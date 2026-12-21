---
name: gimp-2-10-read-image-size
description: Reads the open image's size in pixels. Returns the window title containing width x height. Works on GNU Image Manipulation Program; returns window title containing the size, e.g. 400x300.
---

# Gimp 2 10 Read Image Size

Reads the open image's size in pixels. Returns the window title containing width x height.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10+gimp-2-10-12211545-24ab`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_read_image_size` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: window title containing the size, e.g. 400x300

## Steps (what the tool does in the app)

1. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#33, L2#48.
