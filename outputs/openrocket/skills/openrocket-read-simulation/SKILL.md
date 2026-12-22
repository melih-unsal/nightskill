---
name: openrocket-read-simulation
description: Reads every setting of a row of 'Flight simulations' without changing it. Works on OpenRocket; returns the settings as one JSON record, numbers with their unit.
---

# Openrocket Read Simulation

Reads every setting of a row of 'Flight simulations' without changing it.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_read_simulation` on the `nightskill-openrocket` MCP server
(`item`: which table row: its name as the app shows it, e.g. 'Simulation 1').
It returns: the settings as one JSON record, numbers with their unit

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click page tab 'Flight simulations'
3. Click table row '{item}'
4. Click push button 'Edit simulation'
5. Read every field of the open form, tab by tab
6. Click push button 'Close'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
