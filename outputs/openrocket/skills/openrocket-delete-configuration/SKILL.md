---
name: openrocket-delete-configuration
description: Deletes the currently selected flight configuration. Returns the options of the Flight configuration combo box. Works on OpenRocket; returns Remaining configuration names.
---

# Openrocket Delete Configuration

Deletes the currently selected flight configuration. Returns the options of the Flight configuration combo box.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_delete_configuration` on the `nightskill-openrocket` MCP server
(no arguments).
It returns: Remaining configuration names

**Destructive:** clicks push button 'Delete Configuration'. The MCP server marks it with `destructiveHint`, so clients ask
before running it. Confirm with the user before you call it.

## Steps (what the tool does in the app)

1. Click page tab 'Motors & Configuration'
2. Click push button 'Delete Configuration'
3. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
