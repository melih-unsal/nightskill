---
name: openrocket-set-fins
description: Sets the number of fins of the trapezoidal fin set and applies it with OK. Returns the design window title. Works on OpenRocket; returns window title of the design.
---

# Openrocket Set Fins

Sets the number of fins of the trapezoidal fin set and applies it with OK. Returns the design window title.

Learned automatically by nightskill from OpenRocket (run `openrocket-12211953-9002+openrocket-12211917-db03`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_set_fins` on the `nightskill-openrocket` MCP server
(`count`: Number of fins, e.g. 4).
It returns: window title of the design

## Steps (what the tool does in the app)

1. Click page tab 'Rocket design'
2. Click tree item 'Trapezoidal fin set'
3. Click push button 'Edit'
4. Type `{count}` into spin button 'The number of fins in the fin set.' (replacing its content)
5. Press `Tab`
6. Click push button 'OK'
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#183, L2#175.
