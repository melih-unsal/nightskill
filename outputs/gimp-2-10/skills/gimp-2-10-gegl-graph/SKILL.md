---
name: gimp-2-10-gegl-graph
description: Applies the GEGL graph filter with its default graph to the active layer. Returns the window title after it is applied. Works on GNU Image Manipulation Program; returns window title after applying GEGL graph.
---

# Gimp 2 10 Gegl Graph

Applies the GEGL graph filter with its default graph to the active layer. Returns the window title after it is applied.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_gegl_graph` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: window title after applying GEGL graph

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Generic'
3. Click menu item 'GEGL graph...'
4. Click push button 'OK'
5. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
