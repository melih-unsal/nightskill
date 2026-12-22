---
name: openrocket-set-centering-ring
description: Changes any settings of 'Centering ring' in one call: Thickness, Outer diameter, Automatic, Inner diameter, Position relative to, Component material, Override mass, Override center of gravity CG and 3 more. Give only what should change. openrocket_read_configuration shows them all. Works on OpenRocket; returns the window title once the change is applied.
---

# Openrocket Set Centering Ring

Changes any settings of 'Centering ring' in one call: Thickness, Outer diameter, Automatic, Inner diameter, Position relative to, Component material, Override mass, Override center of gravity CG and 3 more. Give only what should change. openrocket_read_configuration shows them all.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_set_centering_ring` on the `nightskill-openrocket` MCP server
(`thickness`: Thickness on the General tab in cm, e.g. 0.2; `outer_diameter`: Outer diameter on the General tab in cm, e.g. 2.3; `automatic`: Automatic on the General tab: on or off; `inner_diameter`: Inner diameter on the General tab in cm, e.g. 1.9; `position_relative_to`: Position relative to on the General tab; `component_material`: Component material on the General tab, one of 33 such as 'ABS - 100% infill (1.05 g/cm³)', 'Acrylic (1.19 g/cm³)', 'Aluminum (2.7 g/cm³)', 'Balsa (0.17 g/cm³)', 'Basswood (0.5 g/cm³)', 'Birch (0.67 g/cm³)', 'Blue tube (1.3 g/cm³)', 'Brass (8.6 g/cm³)'; `override_mass`: Override mass on the Override tab: on or off; `override_center_of_gravity_cg`: Override center of gravity CG on the Override tab: on or off; `override_coefficient_of_drag_cd`: Override coefficient of drag CD on the Override tab: on or off; `use_default_color`: Use default color on the Appearance tab: on or off; `use_default`: Use default on the Appearance tab: on or off; `item`: which one, by its name in the app (default 'Centering ring')).
It returns: the window title once the change is applied

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click page tab 'Rocket design'
3. Click tree item '{item}'
4. Click push button 'Edit'
5. Click page tab 'General'
6. Type `{thickness}` into spin button 'Thickness' (replacing its content)
7. Press `Tab`
8. Type `{outer_diameter}` into spin button 'Outer diameter' (replacing its content)
9. Press `Tab`
10. Turn check box 'Automatic' on or off, as `automatic` says
11. Type `{inner_diameter}` into spin button 'Inner diameter' (replacing its content)
12. Press `Tab`
13. Choose `{position_relative_to}` in combo box 'Position relative to'
14. Choose `{component_material}` in combo box 'Component material'
15. Click page tab 'Override'
16. Turn check box 'Override mass:' on or off, as `override_mass` says
17. Turn check box 'Override center of gravity CG:' on or off, as `override_center_of_gravity_cg` says
18. Turn check box 'Override coefficient of drag CD:' on or off, as `override_coefficient_of_drag_cd` says
19. Click page tab 'Appearance'
20. Turn check box 'Use default color' on or off, as `use_default_color` says
21. Turn check box 'Use default' on or off, as `use_default` says
22. Click push button 'OK'
23. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
