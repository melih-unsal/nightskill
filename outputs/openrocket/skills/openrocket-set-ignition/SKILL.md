---
name: openrocket-set-ignition
description: Sets when the selected motor configuration ignites (Automatic, Launch or First eject) for one configuration or for all. Returns the configuration table rows after the change. Works on OpenRocket; returns Table rows of the Motors & Configuration tab.
---

# Openrocket Set Ignition

Sets when the selected motor configuration ignites (Automatic, Launch or First eject) for one configuration or for all. Returns the configuration table rows after the change.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_set_ignition` on the `nightskill-openrocket` MCP server
(`configuration`: Motor configuration table row to select, e.g. [B4-4]; `ignition_at`: Ignition event).
It returns: Table rows of the Motors & Configuration tab.

## Steps (what the tool does in the app)

1. Click page tab 'Motors & Configuration'
2. Click page tab 'Motors'
3. Click table row '{configuration}'
4. Click push button 'Select ignition'
5. Click radio button 'Change all configurations using the default ignition event'
6. Choose `{ignition_at}` in combo box 'Ignition at'
7. Click push button 'OK'
8. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
