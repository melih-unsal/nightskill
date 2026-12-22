---
name: openrocket-save-as-overwrite
description: Saves the open rocket design under a different file name with File > Save as, confirming overwrite if the name exists. Returns the window title. Works on OpenRocket; returns window title.
---

# Openrocket Save As Overwrite

Saves the open rocket design under a different file name with File > Save as, confirming overwrite if the name exists. Returns the window title.

Learned automatically by nightskill from OpenRocket (run `openrocket-12212330-fa1c`, 2026-12-22).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_save_as_overwrite` on the `nightskill-openrocket` MCP server
(`filename`: File name to save as, e.g. simple-rocket-copy.ork).
It returns: window title

## Steps (what the tool does in the app)

1. Click menu 'File'
2. Click menu item 'Save as…'
3. Type `{filename}` into text 'File Name:' (replacing its content)
4. Click push button 'Save'
5. Click push button 'Yes' if it shows
6. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
