---
name: gimp-2-10-set-fg-color
description: Set the foreground paint color of the open image to a hex code. Returns the hex value shown in the Colors dock. Works on GNU Image Manipulation Program; returns the hex value in the Colors dock.
---

# Gimp 2 10 Set Fg Color

Set the foreground paint color of the open image to a hex code. Returns the hex value shown in the Colors dock.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10+gimp-2-10-12211545-24ab`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_set_fg_color` on the `nightskill-gimp-2-10` MCP server
(`color`: Hex color such as 1e88e5 (no #)).
It returns: the hex value in the Colors dock

## Steps (what the tool does in the app)

1. Click menu 'Windows'
2. Click menu 'Dockable Dialogs'
3. Click menu item 'Colors'
4. Type `{color}` into text 'Hexadecimal color notation as used in HTML and CSS.  This en' (replacing its content)
5. Press `Return`
6. Read the result (element of text 'Hexadecimal color notation as used in HTML and CSS.  This entry also accepts CSS')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#262, L2#267, L2#365, L2#397.
