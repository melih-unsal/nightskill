---
name: sweethome3d-set-modify-furniture
description: Changes any settings of 'Coffee table' in one call: Name, Description, Price, X (cm), Y (cm), Elevation (cm), Angle (°), Width (cm) and 2 more. Give only what should change. sweethome3d_read_modify_furniture shows them all. Works on Sweet Home 3D; returns the window title once the change is applied.
---

# Sweethome3D Set Modify Furniture

Changes any settings of 'Coffee table' in one call: Name, Description, Price, X (cm), Y (cm), Elevation (cm), Angle (°), Width (cm) and 2 more. Give only what should change. sweethome3d_read_modify_furniture shows them all.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_set_modify_furniture` on the `nightskill-sweethome3d` MCP server
(`name`: a new name: it is called by it afterwards; `description`: Description; `price`: Price, e.g. 79; `x_cm`: X (cm), e.g. 260; `y_cm`: Y (cm), e.g. 250; `elevation_cm`: Elevation (cm), e.g. 0; `angle`: Angle (°), e.g. 0; `width_cm`: Width (cm), e.g. 125; `depth_cm`: Depth (cm), e.g. 46; `height_cm`: Height (cm), e.g. 40; `item`: which one, by its name in the app (default 'Coffee table')).
It returns: the window title once the change is applied

## Steps (what the tool does in the app)

1. Press `Escape`
2. Double click table row '{item}'
3. Type `{name}` into text 'Name:' (replacing its content)
4. Press `Tab`
5. Type `{description}` into text 'Description:' (replacing its content)
6. Press `Tab`
7. Type `{price}` into spin button 'Price:' (replacing its content)
8. Press `Tab`
9. Type `{x_cm}` into spin button 'X (cm):' (replacing its content)
10. Press `Tab`
11. Type `{y_cm}` into spin button 'Y (cm):' (replacing its content)
12. Press `Tab`
13. Type `{elevation_cm}` into spin button 'Elevation (cm):' (replacing its content)
14. Press `Tab`
15. Type `{angle}` into spin button 'Angle (°):' (replacing its content)
16. Press `Tab`
17. Type `{width_cm}` into spin button 'Width (cm):' (replacing its content)
18. Press `Tab`
19. Type `{depth_cm}` into spin button 'Depth (cm):' (replacing its content)
20. Press `Tab`
21. Type `{height_cm}` into spin button 'Height (cm):' (replacing its content)
22. Press `Tab`
23. Click push button 'OK'
24. Read the result (window)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### sweethome3d_set_modify_furniture -> sweethome3d_save_compressed

1. `sweethome3d_set_modify_furniture` (Changes any settings of 'Coffee table' in one call: Name, Description, Price, X (cm), Y (cm), Ele...): leaves the app ready for `sweethome3d_save_compressed`.
2. `sweethome3d_save_compressed` (Saves the open home to its file in compressed form): returns the window title of the saved home.

Example, with the arguments of the test that passed:

```
sweethome3d_set_modify_furniture(item="Armchair \u20ac199.00", price=250)
sweethome3d_save_compressed()  # returns "flat.sh3d - Sweet Home 3D"
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: File > Exit quits the app, which the user rules forbid
