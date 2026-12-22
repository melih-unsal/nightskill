---
name: openrocket-save-design-as
description: Saves the open design under a new file name in the current folder. Returns the window title with the new name. Works on OpenRocket; returns window title containing the saved file name.
---

# Openrocket Save Design As

Saves the open design under a new file name in the current folder. Returns the window title with the new name.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_save_design_as` on the `nightskill-openrocket` MCP server
(`filename`: File name only, e.g. result.ork).
It returns: window title containing the saved file name

## Steps (what the tool does in the app)

1. Press `ctrl+shift+s`
2. Type `{filename}` into text 'File Name:' (replacing its content)
3. Click push button 'Save'
4. Click push button 'Yes' if it shows
5. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
