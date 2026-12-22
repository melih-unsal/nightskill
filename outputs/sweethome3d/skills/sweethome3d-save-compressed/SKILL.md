---
name: sweethome3d-save-compressed
description: Saves the open home to its file in compressed form. Returns the window title, which loses its unsaved marker. Works on Sweet Home 3D; returns the window title of the saved home.
---

# Sweethome3D Save Compressed

Saves the open home to its file in compressed form. Returns the window title, which loses its unsaved marker.

Learned automatically by nightskill from Sweet Home 3D (run `sweethome3d-12221240-25ed`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `sweethome3d_save_compressed` on the `nightskill-sweethome3d` MCP server
(no arguments).
It returns: the window title of the saved home

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu item 'Modify...' if it shows
3. Press `Escape`
4. Click menu 'File'
5. Click menu item 'Save and compress'
6. Wait 1.0 s
7. Read the result (window)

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
