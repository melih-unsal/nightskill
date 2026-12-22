---
name: openrocket-set-mass-component
description: Changes any settings of 'Wadding' in one call: Mass type, Mass, Approximate density, Length, Diameter, Automatic, Position relative to, Radial distance and 6 more. Give only what should change. openrocket_read_configuration shows them all. Works on OpenRocket; returns the window title once the change is applied.
---

# Openrocket Set Mass Component

Changes any settings of 'Wadding' in one call: Mass type, Mass, Approximate density, Length, Diameter, Automatic, Position relative to, Radial distance and 6 more. Give only what should change. openrocket_read_configuration shows them all.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_set_mass_component` on the `nightskill-openrocket` MCP server
(`mass_type`: Mass type on the General tab; `mass`: Mass on the General tab in g, e.g. 2; `approximate_density`: Approximate density on the General tab in g/cm³, e.g. 0.16; `length`: Length on the General tab in cm, e.g. 3; `diameter`: Diameter on the General tab in cm, e.g. 2.3; `automatic`: Automatic on the General tab: on or off; `position_relative_to`: Position relative to on the General tab; `radial_distance`: Radial distance on the Radial position tab in cm, e.g. 0; `radial_direction`: Radial direction on the Radial position tab in °, e.g. 0; `override_mass`: Override mass on the Override tab: on or off; `override_center_of_gravity_cg`: Override center of gravity CG on the Override tab: on or off; `override_coefficient_of_drag_cd`: Override coefficient of drag CD on the Override tab: on or off; `use_default_color`: Use default color on the Appearance tab: on or off; `use_default`: Use default on the Appearance tab: on or off; `item`: which one, by its name in the app (default 'Wadding')).
It returns: the window title once the change is applied

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click page tab 'Rocket design'
3. Click tree item '{item}'
4. Click push button 'Edit'
5. Click page tab 'General'
6. Choose `{mass_type}` in combo box 'Mass type'
7. Type `{mass}` into spin button 'Mass' (replacing its content)
8. Press `Tab`
9. Type `{approximate_density}` into spin button 'Approximate density' (replacing its content)
10. Press `Tab`
11. Type `{length}` into spin button 'Length' (replacing its content)
12. Press `Tab`
13. Type `{diameter}` into spin button 'Diameter' (replacing its content)
14. Press `Tab`
15. Turn check box 'Automatic' on or off, as `automatic` says
16. Choose `{position_relative_to}` in combo box 'Position relative to'
17. Click page tab 'Radial position'
18. Type `{radial_distance}` into spin button 'Radial distance' (replacing its content)
19. Press `Tab`
20. Type `{radial_direction}` into spin button 'Radial direction' (replacing its content)
21. Press `Tab`
22. Click page tab 'Override'
23. Turn check box 'Override mass:' on or off, as `override_mass` says
24. Turn check box 'Override center of gravity CG:' on or off, as `override_center_of_gravity_cg` says
25. Turn check box 'Override coefficient of drag CD:' on or off, as `override_coefficient_of_drag_cd` says
26. Click page tab 'Appearance'
27. Turn check box 'Use default color' on or off, as `use_default_color` says
28. Turn check box 'Use default' on or off, as `use_default` says
29. Click push button 'OK'
30. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
