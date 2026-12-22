---
name: openrocket-set-parachute
description: Changes any settings of 'Parachute' in one call: Diameter, Material, Drag coefficient CD, Number of lines, Line length, Position relative to, Packed length, Packed diameter and 8 more. Give only what should change. openrocket_read_configuration shows them all. Works on OpenRocket; returns the window title once the change is applied.
---

# Openrocket Set Parachute

Changes any settings of 'Parachute' in one call: Diameter, Material, Drag coefficient CD, Number of lines, Line length, Position relative to, Packed length, Packed diameter and 8 more. Give only what should change. openrocket_read_configuration shows them all.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_set_parachute` on the `nightskill-openrocket` MCP server
(`diameter`: Diameter on the General tab in cm, e.g. 30; `material`: Material on the General tab, one of 'Cellophane (18 g/m²)', 'Crêpe paper (25 g/m²)', 'Mylar (21 g/m²)', 'Paper (office) (80 g/m²)', 'Polyethylene (heavy) (40 g/m²)', 'Polyethylene (thin) (15 g/m²)', 'Ripstop nylon (67 g/m²)', 'Silk (60 g/m²)', '(ud) Ripstop nylon (67 g/m²)'; `drag_coefficient_cd`: Drag coefficient CD on the General tab, e.g. 0.800; `number_of_lines`: Number of lines on the General tab, e.g. 6; `line_length`: Line length on the General tab in cm, e.g. 30; `position_relative_to`: Position relative to on the General tab; `packed_length`: Packed length on the General tab in cm, e.g. 4.2; `packed_diameter`: Packed diameter on the General tab in cm, e.g. 1.8; `automatic`: Automatic on the General tab: on or off; `radial_distance`: Radial distance on the Radial position tab in cm, e.g. 0; `radial_direction`: Radial direction on the Radial position tab in °, e.g. 0; `override_mass`: Override mass on the Override tab: on or off; `override_center_of_gravity_cg`: Override center of gravity CG on the Override tab: on or off; `override_coefficient_of_drag_cd`: Override coefficient of drag CD on the Override tab: on or off; `use_default_color`: Use default color on the Appearance tab: on or off; `use_default`: Use default on the Appearance tab: on or off; `item`: which one, by its name in the app (default 'Parachute')).
It returns: the window title once the change is applied

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click page tab 'Rocket design'
3. Click tree item '{item}'
4. Click push button 'Edit'
5. Click page tab 'General'
6. Type `{diameter}` into spin button 'Diameter' (replacing its content)
7. Press `Tab`
8. Choose `{material}` in combo box 'Material'
9. Type `{drag_coefficient_cd}` into spin button 'Drag coefficient CD' (replacing its content)
10. Press `Tab`
11. Type `{number_of_lines}` into spin button 'Number of lines' (replacing its content)
12. Press `Tab`
13. Type `{line_length}` into spin button 'Line length' (replacing its content)
14. Press `Tab`
15. Choose `{position_relative_to}` in combo box 'Position relative to'
16. Type `{packed_length}` into spin button 'Packed length' (replacing its content)
17. Press `Tab`
18. Type `{packed_diameter}` into spin button 'Packed diameter' (replacing its content)
19. Press `Tab`
20. Turn check box 'Automatic' on or off, as `automatic` says
21. Click page tab 'Radial position'
22. Type `{radial_distance}` into spin button 'Radial distance' (replacing its content)
23. Press `Tab`
24. Type `{radial_direction}` into spin button 'Radial direction' (replacing its content)
25. Press `Tab`
26. Click page tab 'Override'
27. Turn check box 'Override mass:' on or off, as `override_mass` says
28. Turn check box 'Override center of gravity CG:' on or off, as `override_center_of_gravity_cg` says
29. Turn check box 'Override coefficient of drag CD:' on or off, as `override_coefficient_of_drag_cd` says
30. Click page tab 'Appearance'
31. Turn check box 'Use default color' on or off, as `use_default_color` says
32. Turn check box 'Use default' on or off, as `use_default` says
33. Click push button 'OK'
34. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
