---
name: openrocket-set-body-tube-length
description: Sets the body tube length in the Body Tube configuration dialog and applies it with OK. Returns the design window title. Works on OpenRocket; returns window title of the design (asterisk marks modified).
---

# Openrocket Set Body Tube Length

Sets the body tube length in the Body Tube configuration dialog and applies it with OK. Returns the design window title.

Learned automatically by nightskill from OpenRocket (run `openrocket-12211953-9002+openrocket-12211917-db03`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_set_body_tube_length` on the `nightskill-openrocket` MCP server
(`length`: New body tube length, e.g. 24).
It returns: window title of the design (asterisk marks modified)

## Steps (what the tool does in the app)

1. Click page tab 'Rocket design'
2. Click tree item 'Body tube'
3. Click push button 'Edit'
4. Type `{length}` into spin button 'Length' (replacing its content)
5. Press `Tab`
6. Click push button 'OK'
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#163, L2#165.
