---
name: openrocket-list-configurations
description: Lists the flight configurations and the motors mounted in the open design on the Motors & Configuration tab. Returns the visible configuration label and motors such as [A8-3] and [B4-4]. Works on OpenRocket; returns Text of the Motors & Configuration tab with mounts, motors and configuration label.
---

# Openrocket List Configurations

Lists the flight configurations and the motors mounted in the open design on the Motors & Configuration tab. Returns the visible configuration label and motors such as [A8-3] and [B4-4].

Learned automatically by nightskill from OpenRocket (run `openrocket-12211953-9002+openrocket-12211917-db03`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_list_configurations` on the `nightskill-openrocket` MCP server
(no arguments).
It returns: Text of the Motors & Configuration tab with mounts, motors and configuration label.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click page tab 'Motors & Configuration'
3. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#77, L2#137, L2#142, L2#143.
