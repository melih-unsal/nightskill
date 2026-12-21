---
name: openrocket-set-nose-cone
description: Sets the nose cone length (and optionally the shape) in the Nose Cone configuration dialog and applies it with OK. Returns the Length now shown after reopening is not needed; returns the design window title. Works on OpenRocket; returns window title of the design (asterisk marks modified).
---

# Openrocket Set Nose Cone

Sets the nose cone length (and optionally the shape) in the Nose Cone configuration dialog and applies it with OK. Returns the Length now shown after reopening is not needed; returns the design window title.

Learned automatically by nightskill from OpenRocket (run `openrocket-12211953-9002+openrocket-12211917-db03`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_set_nose_cone` on the `nightskill-openrocket` MCP server
(`length`: New nose cone length, e.g. 12).
It returns: window title of the design (asterisk marks modified)

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click page tab 'Rocket design'
3. Click tree item 'Nose cone'
4. Click push button 'Edit'
5. Type `{length}` into spin button 'Length' (replacing its content)
6. Press `Tab`
7. Click push button 'OK'
8. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#221, L2#162, L2#201, L2#205.
