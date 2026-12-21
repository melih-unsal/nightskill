---
name: openrocket-read-file-name
description: Reads the window title of the open design, which holds the design name and its file name. Returns the window title. Works on OpenRocket; returns Window title such as 'A simple model rocket (simple-rocket.ork)'.
---

# Openrocket Read File Name

Reads the window title of the open design, which holds the design name and its file name. Returns the window title.

Learned automatically by nightskill from OpenRocket (run `openrocket-12211953-9002+openrocket-12211917-db03`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `openrocket_read_file_name` on the `nightskill-openrocket` MCP server
(no arguments).
It returns: Window title such as 'A simple model rocket (simple-rocket.ork)'.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#99, L2#141.
