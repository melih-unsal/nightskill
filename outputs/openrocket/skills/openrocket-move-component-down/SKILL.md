---
name: openrocket-move-component-down
description: Moves a component of the rocket design (e.g. Nose cone) one position down in the component tree. Returns the component tree item names in their new order. Works on OpenRocket; returns Names of the component tree items in the new order.
---

# Openrocket Move Component Down

Moves a component of the rocket design (e.g. Nose cone) one position down in the component tree. Returns the component tree item names in their new order.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_move_component_down` on the `nightskill-openrocket` MCP server
(`component`: Name of the tree item to move, e.g. Nose cone).
It returns: Names of the component tree items in the new order.

## Steps (what the tool does in the app)

1. Click page tab 'Rocket design'
2. Click tree item '{component}'
3. Click push button 'Move down'
4. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
