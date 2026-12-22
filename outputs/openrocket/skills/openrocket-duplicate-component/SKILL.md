---
name: openrocket-duplicate-component
description: Duplicates a component of the rocket design tree. Returns the tree items after duplicating. Works on OpenRocket; returns tree items after duplicating.
---

# Openrocket Duplicate Component

Duplicates a component of the rocket design tree. Returns the tree items after duplicating.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_duplicate_component` on the `nightskill-openrocket` MCP server
(`component`: Tree item name to duplicate, e.g. Trapezoidal fin set).
It returns: tree items after duplicating

## Steps (what the tool does in the app)

1. Click page tab 'Rocket design'
2. Click tree item '{component}'
3. Click push button 'Duplicate'
4. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#54.
