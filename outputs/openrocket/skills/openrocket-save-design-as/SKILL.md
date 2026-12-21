---
name: openrocket-save-design-as
description: Saves the open design under a new bare file name in the Documents folder. Returns the window title showing the new file name. Works on OpenRocket; returns Window title containing the new file name.
---

# Openrocket Save Design As

Saves the open design under a new bare file name in the Documents folder. Returns the window title showing the new file name.

Learned automatically by nightskill from OpenRocket (run `openrocket-12211953-9002+openrocket-12211917-db03`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_save_design_as` on the `nightskill-openrocket` MCP server
(`file_name`: Bare file name without slashes, e.g. my-rocket.ork).
It returns: Window title containing the new file name.

## Steps (what the tool does in the app)

1. Press `ctrl+shift+s`
2. Type `{file_name}` into text 'File Name:' (replacing its content)
3. Click push button 'Save'
4. Click push button 'Yes' if it shows
5. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#73, L2#93, L2#95, L2#99.
