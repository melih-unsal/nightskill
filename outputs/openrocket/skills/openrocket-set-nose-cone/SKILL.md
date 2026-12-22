---
name: openrocket-set-nose-cone
description: Changes any settings of 'Nose cone' in one call: Nose cone shape, Length, Base diameter, Wall thickness, Filled, Flip to tail cone, Component material, Component finish and 10 more. Give only what should change. openrocket_read_configuration shows them all. Works on OpenRocket; returns the window title once the change is applied.
---

# Openrocket Set Nose Cone

Changes any settings of 'Nose cone' in one call: Nose cone shape, Length, Base diameter, Wall thickness, Filled, Flip to tail cone, Component material, Component finish and 10 more. Give only what should change. openrocket_read_configuration shows them all.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_set_nose_cone` on the `nightskill-openrocket` MCP server
(`nose_cone_shape`: Nose cone shape on the General tab; `length`: Length on the General tab in cm, e.g. 10; `base_diameter`: Base diameter on the General tab in cm, e.g. 2.5; `wall_thickness`: Wall thickness on the General tab in cm, e.g. 0.2; `filled`: Filled on the General tab: on or off; `flip_to_tail_cone`: Flip to tail cone on the General tab: on or off; `component_material`: Component material on the General tab, one of 33 such as 'ABS - 100% infill (1.05 g/cm³)', 'Acrylic (1.19 g/cm³)', 'Aluminum (2.7 g/cm³)', 'Balsa (0.17 g/cm³)', 'Basswood (0.5 g/cm³)', 'Birch (0.67 g/cm³)', 'Blue tube (1.3 g/cm³)', 'Brass (8.6 g/cm³)'; `component_finish`: Component finish on the General tab, one of 'Rough (500 µm)', 'Rough unfinished (250 µm)', 'Unfinished (150 µm)', 'Regular paint (60 µm)', 'Smooth paint (20 µm)', 'Optimum paint (5 µm)', 'Aircraft sheet-metal (2 µm)', 'Finished/polished surface (0.5 µm)', 'Mirror surface (0 µm)'; `diameter`: Diameter on the Shoulder tab in cm, e.g. 2.3; `shoulder_length`: Length in cm, e.g. 2; `thickness`: Thickness on the Shoulder tab in cm, e.g. 0.2; `end_capped`: End capped on the Shoulder tab: on or off; `override_mass`: Override mass on the Override tab: on or off; `override_center_of_gravity_cg`: Override center of gravity CG on the Override tab: on or off; `override_coefficient_of_drag_cd`: Override coefficient of drag CD on the Override tab: on or off; `use_default_color`: Use default color on the Appearance tab: on or off; `use_separate_appearance_for_outside_and`: Use separate appearance for outside and inside on the Appearance tab: on or off; `use_default`: Use default on the Appearance tab: on or off; `item`: which one, by its name in the app (default 'Nose cone')).
It returns: the window title once the change is applied

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click page tab 'Rocket design'
3. Click tree item '{item}'
4. Click push button 'Edit'
5. Click page tab 'General'
6. Choose `{nose_cone_shape}` in combo box 'Nose cone shape'
7. Type `{length}` into spin button 'Length' (replacing its content)
8. Press `Tab`
9. Type `{base_diameter}` into spin button 'Base diameter' (replacing its content)
10. Press `Tab`
11. Type `{wall_thickness}` into spin button 'Wall thickness' (replacing its content)
12. Press `Tab`
13. Turn check box 'Filled' on or off, as `filled` says
14. Turn check box 'Flip to tail cone' on or off, as `flip_to_tail_cone` says
15. Choose `{component_material}` in combo box 'Component material'
16. Choose `{component_finish}` in combo box 'Component finish'
17. Click page tab 'Shoulder'
18. Type `{diameter}` into spin button 'Diameter' (replacing its content)
19. Press `Tab`
20. Type `{shoulder_length}` into spin button 'Length' (replacing its content)
21. Press `Tab`
22. Type `{thickness}` into spin button 'Thickness' (replacing its content)
23. Press `Tab`
24. Turn check box 'End capped' on or off, as `end_capped` says
25. Click page tab 'Override'
26. Turn check box 'Override mass:' on or off, as `override_mass` says
27. Turn check box 'Override center of gravity CG:' on or off, as `override_center_of_gravity_cg` says
28. Turn check box 'Override coefficient of drag CD:' on or off, as `override_coefficient_of_drag_cd` says
29. Click page tab 'Appearance'
30. Turn check box 'Use default color' on or off, as `use_default_color` says
31. Turn check box 'Use separate appearance for outside and inside' on or off, as `use_separate_appearance_for_outside_and` says
32. Turn check box 'Use default' on or off, as `use_default` says
33. Click push button 'OK'
34. Read the result (window)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### openrocket_set_nose_cone -> openrocket_save_decal

1. `openrocket_set_nose_cone` (Changes any settings of 'Nose cone' in one call: Nose cone shape, Length, Base diameter, Wall thi...): leaves the app ready for `openrocket_save_decal`.
2. `openrocket_save_decal` (Exports a decal image of the design as a PNG file): returns window title.

Example, with the arguments of the test that passed:

```
openrocket_set_nose_cone(length=12)
openrocket_save_decal(decal="decals/TailStripe.png", file_name="/tmp/nightskill-samples/TailStripe2.png")  # shows "*A simple model rocket"
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
