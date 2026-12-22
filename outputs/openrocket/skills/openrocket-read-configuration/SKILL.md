---
name: openrocket-read-configuration
description: Reads every setting of a row of 'Rocket design' without changing it. item: A simple model rocket, Sustainer, Nose cone, Body tube, Parachute, Shock cord, Wadding, Launch lug, Trapezoidal fin set, Centering ring, Inner Tube, Engine block. Works on OpenRocket; returns the settings as one JSON record, numbers with their unit.
---

# Openrocket Read Configuration

Reads every setting of a row of 'Rocket design' without changing it. item: A simple model rocket, Sustainer, Nose cone, Body tube, Parachute, Shock cord, Wadding, Launch lug, Trapezoidal fin set, Centering ring, Inner Tube, Engine block.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_read_configuration` on the `nightskill-openrocket` MCP server
(`item`: which one, by its name in the app: A simple model rocket, Sustainer, Nose cone, Body tube, Parachute, Shock cord, Wadding, Launch lug, Trapezoidal fin set, Centering ring, Inner Tube, Engine block, or another one of the open file).
It returns: the settings as one JSON record, numbers with their unit

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click page tab 'Rocket design'
3. Click tree item '{item}'
4. Click push button 'Edit'
5. Read every field of the open form, tab by tab
6. Click push button 'Cancel'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
