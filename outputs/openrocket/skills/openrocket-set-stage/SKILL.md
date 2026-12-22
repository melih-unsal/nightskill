---
name: openrocket-set-stage
description: Changes any settings of 'Sustainer' in one call: Override mass, Override center of gravity CG, Override coefficient of drag CD. Give only what should change. openrocket_read_configuration shows them all. Works on OpenRocket; returns the window title once the change is applied.
---

# Openrocket Set Stage

Changes any settings of 'Sustainer' in one call: Override mass, Override center of gravity CG, Override coefficient of drag CD. Give only what should change. openrocket_read_configuration shows them all.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_set_stage` on the `nightskill-openrocket` MCP server
(`override_mass`: Override mass on the Override tab: on or off; `override_center_of_gravity_cg`: Override center of gravity CG on the Override tab: on or off; `override_coefficient_of_drag_cd`: Override coefficient of drag CD on the Override tab: on or off; `item`: which one, by its name in the app (default 'Sustainer')).
It returns: the window title once the change is applied

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click page tab 'Rocket design'
3. Click tree item '{item}'
4. Click push button 'Edit'
5. Click page tab 'Override'
6. Turn check box 'Override mass:' on or off, as `override_mass` says
7. Turn check box 'Override center of gravity CG:' on or off, as `override_center_of_gravity_cg` says
8. Turn check box 'Override coefficient of drag CD:' on or off, as `override_coefficient_of_drag_cd` says
9. Click push button 'OK'
10. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
