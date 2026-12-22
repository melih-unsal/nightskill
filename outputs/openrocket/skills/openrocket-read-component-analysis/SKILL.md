---
name: openrocket-read-component-analysis
description: Reads the window 'Component analysis': its tables General, Stability, Drag characteristics, Roll dynamics and its fields, without changing anything. Works on OpenRocket; returns one JSON record: each field with its value and unit, each table as a list of its rows.
---

# Openrocket Read Component Analysis

Reads the window 'Component analysis': its tables General, Stability, Drag characteristics, Roll dynamics and its fields, without changing anything.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_read_component_analysis` on the `nightskill-openrocket` MCP server
(no arguments).
It returns: one JSON record: each field with its value and unit, each table as a list of its rows

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Tools'
3. Click menu item 'Component analysis'
4. Read every field of the open form, tab by tab
5. Click push button 'Close'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
