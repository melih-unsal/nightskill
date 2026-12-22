---
name: openrocket-set-trapezoidal-fin-set
description: Changes any settings of 'Trapezoidal fin set' in one call: Number of fins, Fin cant, Root chord, Tip chord, Height, Sweep length, Sweep angle, Fin cross section and 16 more. Give only what should change. openrocket_read_configuration shows them all. Works on OpenRocket; returns the window title once the change is applied.
---

# Openrocket Set Trapezoidal Fin Set

Changes any settings of 'Trapezoidal fin set' in one call: Number of fins, Fin cant, Root chord, Tip chord, Height, Sweep length, Sweep angle, Fin cross section and 16 more. Give only what should change. openrocket_read_configuration shows them all.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_set_trapezoidal_fin_set` on the `nightskill-openrocket` MCP server
(`number_of_fins`: Number of fins on the General tab, e.g. 3; `fin_cant`: Fin cant on the General tab in °, e.g. 0; `root_chord`: Root chord on the General tab in cm, e.g. 5.08; `tip_chord`: Tip chord on the General tab in cm, e.g. 5.08; `height`: Height on the General tab in cm, e.g. 3; `sweep_length`: Sweep length on the General tab in cm, e.g. 2.54; `sweep_angle`: Sweep angle on the General tab in °, e.g. 40.3; `fin_cross_section`: Fin cross section on the General tab; `thickness`: Thickness on the General tab in cm, e.g. 0.2; `position_relative_to`: Position relative to on the General tab; `fin_rotation`: Fin rotation on the General tab in °, e.g. 0; `component_material`: Component material on the General tab, one of 33 such as 'ABS - 100% infill (1.05 g/cm³)', 'Acrylic (1.19 g/cm³)', 'Aluminum (2.7 g/cm³)', 'Balsa (0.17 g/cm³)', 'Basswood (0.5 g/cm³)', 'Birch (0.67 g/cm³)', 'Blue tube (1.3 g/cm³)', 'Brass (8.6 g/cm³)'; `component_finish`: Component finish on the General tab, one of 'Rough (500 µm)', 'Rough unfinished (250 µm)', 'Unfinished (150 µm)', 'Regular paint (60 µm)', 'Smooth paint (20 µm)', 'Optimum paint (5 µm)', 'Aircraft sheet-metal (2 µm)', 'Finished/polished surface (0.5 µm)', 'Mirror surface (0 µm)'; `fillet_radius`: Fillet radius on the General tab in cm, e.g. 0; `fillet_material`: Fillet material on the General tab, one of 33 such as 'ABS - 100% infill (1.05 g/cm³)', 'Acrylic (1.19 g/cm³)', 'Aluminum (2.7 g/cm³)', 'Balsa (0.17 g/cm³)', 'Basswood (0.5 g/cm³)', 'Birch (0.67 g/cm³)', 'Blue tube (1.3 g/cm³)', 'Brass (8.6 g/cm³)'; `tab_length`: Tab length on the Fin tabs tab in cm, e.g. 5; `tab_height`: Tab height on the Fin tabs tab in cm, e.g. 0; `tab_position`: Tab position on the Fin tabs tab in cm, e.g. 0; `override_mass`: Override mass on the Override tab: on or off; `override_center_of_gravity_cg`: Override center of gravity CG on the Override tab: on or off; `override_coefficient_of_drag_cd`: Override coefficient of drag CD on the Override tab: on or off; `use_default_color`: Use default color on the Appearance tab: on or off; `use_separate_appearance_for_left_and_rig`: Use separate appearance for left and right side(s) on the Appearance tab: on or off; `use_default`: Use default on the Appearance tab: on or off; `item`: which one, by its name in the app (default 'Trapezoidal fin set')).
It returns: the window title once the change is applied

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click page tab 'Rocket design'
3. Click tree item '{item}'
4. Click push button 'Edit'
5. Click page tab 'General'
6. Type `{number_of_fins}` into spin button 'Number of fins' (replacing its content)
7. Press `Tab`
8. Type `{fin_cant}` into spin button 'Fin cant' (replacing its content)
9. Press `Tab`
10. Type `{root_chord}` into spin button 'Root chord' (replacing its content)
11. Press `Tab`
12. Type `{tip_chord}` into spin button 'Tip chord' (replacing its content)
13. Press `Tab`
14. Type `{height}` into spin button 'Height' (replacing its content)
15. Press `Tab`
16. Type `{sweep_length}` into spin button 'Sweep length' (replacing its content)
17. Press `Tab`
18. Type `{sweep_angle}` into spin button 'Sweep angle' (replacing its content)
19. Press `Tab`
20. Choose `{fin_cross_section}` in combo box 'Fin cross section'
21. Type `{thickness}` into spin button 'Thickness' (replacing its content)
22. Press `Tab`
23. Choose `{position_relative_to}` in combo box 'Position relative to'
24. Type `{fin_rotation}` into spin button 'Fin rotation' (replacing its content)
25. Press `Tab`
26. Choose `{component_material}` in combo box 'Component material'
27. Choose `{component_finish}` in combo box 'Component finish'
28. Type `{fillet_radius}` into spin button 'Fillet radius' (replacing its content)
29. Press `Tab`
30. Choose `{fillet_material}` in combo box 'Fillet material'
31. Click page tab 'Fin tabs'
32. Type `{tab_length}` into spin button 'Tab length' (replacing its content)
33. Press `Tab`
34. Type `{tab_height}` into spin button 'Tab height' (replacing its content)
35. Press `Tab`
36. Type `{tab_position}` into spin button 'Tab position' (replacing its content)
37. Press `Tab`
38. Click page tab 'Override'
39. Turn check box 'Override mass:' on or off, as `override_mass` says
40. Turn check box 'Override center of gravity CG:' on or off, as `override_center_of_gravity_cg` says
41. Turn check box 'Override coefficient of drag CD:' on or off, as `override_coefficient_of_drag_cd` says
42. Click page tab 'Appearance'
43. Turn check box 'Use default color' on or off, as `use_default_color` says
44. Turn check box 'Use separate appearance for left and right side(s)' on or off, as `use_separate_appearance_for_left_and_rig` says
45. Turn check box 'Use default' on or off, as `use_default` says
46. Click push button 'OK'
47. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
