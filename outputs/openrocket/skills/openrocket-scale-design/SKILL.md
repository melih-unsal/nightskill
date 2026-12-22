---
name: openrocket-scale-design
description: Scales the rocket by a percentage. Returns the scale dialog values read back after the change. Works on OpenRocket; returns scale dialog fields.
---

# Openrocket Scale Design

Scales the rocket by a percentage. Returns the scale dialog values read back after the change.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_scale_design` on the `nightskill-openrocket` MCP server
(`scale_target`: What to scale; `scaling_percent`: Percent, e.g. 150).
It returns: scale dialog fields

## Steps (what the tool does in the app)

1. Click page tab 'Rocket design'
2. Click menu 'Edit'
3. Click menu item 'Scale'
4. Choose `{scale_target}` in combo box 'Scale'
5. Type `{scaling_percent}` into text 'Scaling to apply' (replacing its content)
6. Press `Tab`
7. Click push button 'Scale'
8. Click menu 'Edit'
9. Click menu item 'Scale'
10. Read every field of the open form, tab by tab
11. Click push button 'Cancel'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
