---
name: openrocket-set-shock-cord
description: Changes any settings of 'Shock cord' in one call: Shock cord length, Shock cord material, Position relative to, Packed length, Packed diameter, Automatic, Radial distance, Radial direction and 5 more. Give only what should change. openrocket_read_configuration shows them all. Works on OpenRocket; returns the window title once the change is applied.
---

# Openrocket Set Shock Cord

Changes any settings of 'Shock cord' in one call: Shock cord length, Shock cord material, Position relative to, Packed length, Packed diameter, Automatic, Radial distance, Radial direction and 5 more. Give only what should change. openrocket_read_configuration shows them all.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_set_shock_cord` on the `nightskill-openrocket` MCP server
(`shock_cord_length`: Shock cord length on the General tab in cm, e.g. 40; `shock_cord_material`: Shock cord material on the General tab, one of 43 such as 'Braided nylon (2 mm, 1/16 in) (1 g/m)', 'Braided nylon (3 mm, 1/8 in) (3.5 g/m)', 'Elastic braided cord (flat 10 mm, 3/8 in) (3.81 g/m)', 'Elastic braided cord (flat 13 mm, 1/2 in) (5.51 g/m)', 'Elastic braided cord (flat 3.2 mm, 1/8 in) (1.06 g/m)', 'Elastic braided cord (flat 4 mm, 5/32 in) (2 g/m)', 'Elastic braided cord (flat 6.4 mm, 1/4 in) (2.54 g/m)', 'Elastic braided cord (round 2 mm, 1/16 in) (3.5 g/m)'; `position_relative_to`: Position relative to on the General tab; `packed_length`: Packed length on the General tab in cm, e.g. 5.2; `packed_diameter`: Packed diameter on the General tab in cm, e.g. 1.2; `automatic`: Automatic on the General tab: on or off; `radial_distance`: Radial distance on the Radial position tab in cm, e.g. 0; `radial_direction`: Radial direction on the Radial position tab in °, e.g. 0; `override_mass`: Override mass on the Override tab: on or off; `override_center_of_gravity_cg`: Override center of gravity CG on the Override tab: on or off; `override_coefficient_of_drag_cd`: Override coefficient of drag CD on the Override tab: on or off; `use_default_color`: Use default color on the Appearance tab: on or off; `use_default`: Use default on the Appearance tab: on or off; `item`: which one, by its name in the app (default 'Shock cord')).
It returns: the window title once the change is applied

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click page tab 'Rocket design'
3. Click tree item '{item}'
4. Click push button 'Edit'
5. Click page tab 'General'
6. Type `{shock_cord_length}` into spin button 'Shock cord length' (replacing its content)
7. Press `Tab`
8. Choose `{shock_cord_material}` in combo box 'Shock cord material'
9. Choose `{position_relative_to}` in combo box 'Position relative to'
10. Type `{packed_length}` into spin button 'Packed length' (replacing its content)
11. Press `Tab`
12. Type `{packed_diameter}` into spin button 'Packed diameter' (replacing its content)
13. Press `Tab`
14. Turn check box 'Automatic' on or off, as `automatic` says
15. Click page tab 'Radial position'
16. Type `{radial_distance}` into spin button 'Radial distance' (replacing its content)
17. Press `Tab`
18. Type `{radial_direction}` into spin button 'Radial direction' (replacing its content)
19. Press `Tab`
20. Click page tab 'Override'
21. Turn check box 'Override mass:' on or off, as `override_mass` says
22. Turn check box 'Override center of gravity CG:' on or off, as `override_center_of_gravity_cg` says
23. Turn check box 'Override coefficient of drag CD:' on or off, as `override_coefficient_of_drag_cd` says
24. Click page tab 'Appearance'
25. Turn check box 'Use default color' on or off, as `use_default_color` says
26. Turn check box 'Use default' on or off, as `use_default` says
27. Click push button 'OK'
28. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
