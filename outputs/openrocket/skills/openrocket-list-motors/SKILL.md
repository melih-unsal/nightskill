---
name: openrocket-list-motors
description: Lists the motor mounts and their motors of the current flight configuration on the Motors & Configuration tab. Works on OpenRocket; returns visible texts including mounts and motors like [A8-3].
---

# Openrocket List Motors

Lists the motor mounts and their motors of the current flight configuration on the Motors & Configuration tab.

Learned automatically by nightskill from OpenRocket (run `openrocket-12211953-9002+openrocket-12211917-db03`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_list_motors` on the `nightskill-openrocket` MCP server
(no arguments).
It returns: visible texts including mounts and motors like [A8-3]

## Steps (what the tool does in the app)

1. Click page tab 'Motors & Configuration'
2. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#212, L2#142, L2#143.
