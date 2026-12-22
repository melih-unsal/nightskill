---
name: openrocket-set-launch-lug
description: Changes any settings of 'Launch lug' in one call: Length, Outer diameter, Inner diameter, Thickness, Instance Count, Instance Separation, Position relative to, Rotation and 8 more. Give only what should change. openrocket_read_configuration shows them all. Works on OpenRocket; returns the window title once the change is applied.
---

# Openrocket Set Launch Lug

Changes any settings of 'Launch lug' in one call: Length, Outer diameter, Inner diameter, Thickness, Instance Count, Instance Separation, Position relative to, Rotation and 8 more. Give only what should change. openrocket_read_configuration shows them all.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_set_launch_lug` on the `nightskill-openrocket` MCP server
(`length`: Length on the General tab in cm, e.g. 3.5; `outer_diameter`: Outer diameter on the General tab in cm, e.g. 0.7; `inner_diameter`: Inner diameter on the General tab in cm, e.g. 0.5; `thickness`: Thickness on the General tab in cm, e.g. 0.1; `instance_count`: Instance Count on the General tab, e.g. 1; `instance_separation`: Instance Separation on the General tab in cm, e.g. 0; `position_relative_to`: Position relative to on the General tab; `rotation`: Rotation on the General tab in °, e.g. 19; `component_material`: Component material on the General tab, one of 33 such as 'ABS - 100% infill (1.05 g/cm³)', 'Acrylic (1.19 g/cm³)', 'Aluminum (2.7 g/cm³)', 'Balsa (0.17 g/cm³)', 'Basswood (0.5 g/cm³)', 'Birch (0.67 g/cm³)', 'Blue tube (1.3 g/cm³)', 'Brass (8.6 g/cm³)'; `component_finish`: Component finish on the General tab, one of 'Rough (500 µm)', 'Rough unfinished (250 µm)', 'Unfinished (150 µm)', 'Regular paint (60 µm)', 'Smooth paint (20 µm)', 'Optimum paint (5 µm)', 'Aircraft sheet-metal (2 µm)', 'Finished/polished surface (0.5 µm)', 'Mirror surface (0 µm)'; `override_mass`: Override mass on the Override tab: on or off; `override_center_of_gravity_cg`: Override center of gravity CG on the Override tab: on or off; `override_coefficient_of_drag_cd`: Override coefficient of drag CD on the Override tab: on or off; `use_default_color`: Use default color on the Appearance tab: on or off; `use_separate_appearance_for_outside_and`: Use separate appearance for outside and inside on the Appearance tab: on or off; `use_default`: Use default on the Appearance tab: on or off; `item`: which one, by its name in the app (default 'Launch lug')).
It returns: the window title once the change is applied

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click page tab 'Rocket design'
3. Click tree item '{item}'
4. Click push button 'Edit'
5. Click page tab 'General'
6. Type `{length}` into spin button 'Length' (replacing its content)
7. Press `Tab`
8. Type `{outer_diameter}` into spin button 'Outer diameter' (replacing its content)
9. Press `Tab`
10. Type `{inner_diameter}` into spin button 'Inner diameter' (replacing its content)
11. Press `Tab`
12. Type `{thickness}` into spin button 'Thickness' (replacing its content)
13. Press `Tab`
14. Type `{instance_count}` into spin button 'Instance Count' (replacing its content)
15. Press `Tab`
16. Type `{instance_separation}` into spin button 'Instance Separation' (replacing its content)
17. Press `Tab`
18. Choose `{position_relative_to}` in combo box 'Position relative to'
19. Type `{rotation}` into spin button 'Rotation' (replacing its content)
20. Press `Tab`
21. Choose `{component_material}` in combo box 'Component material'
22. Choose `{component_finish}` in combo box 'Component finish'
23. Click page tab 'Override'
24. Turn check box 'Override mass:' on or off, as `override_mass` says
25. Turn check box 'Override center of gravity CG:' on or off, as `override_center_of_gravity_cg` says
26. Turn check box 'Override coefficient of drag CD:' on or off, as `override_coefficient_of_drag_cd` says
27. Click page tab 'Appearance'
28. Turn check box 'Use default color' on or off, as `use_default_color` says
29. Turn check box 'Use separate appearance for outside and inside' on or off, as `use_separate_appearance_for_outside_and` says
30. Turn check box 'Use default' on or off, as `use_default` says
31. Click push button 'OK'
32. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
