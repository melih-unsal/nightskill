---
name: openrocket-set-motor
description: Sets the motor of the current flight configuration, e.g. [B4-4]. Returns the selected configuration shown in the Flight configuration combo box. Works on OpenRocket; returns the selected flight configuration.
---

# Openrocket Set Motor

Sets the motor of the current flight configuration, e.g. [B4-4]. Returns the selected configuration shown in the Flight configuration combo box.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_set_motor` on the `nightskill-openrocket` MCP server
(`motor`: Motor configuration name exactly as listed).
It returns: the selected flight configuration

## Steps (what the tool does in the app)

1. Click page tab 'Rocket design'
2. Choose `{motor}` in combo box 'Flight configuration'
3. Read the result (element of combo box 'Flight configuration')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
