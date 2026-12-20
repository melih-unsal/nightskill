---
name: gimp-2-10-delete-layer
description: Deletes the active layer of the open image. Returns the window title with the layer count after deletion. Works on GNU Image Manipulation Program; returns Window title showing the layer count.
---

# Gimp 2 10 Delete Layer

Deletes the active layer of the open image. Returns the window title with the layer count after deletion.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12201158-2928`, 2026-12-20).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_delete_layer` on the `nightskill-gimp-2-10` MCP server
(no arguments).
It returns: Window title showing the layer count

**Destructive:** clicks menu item 'Delete Layer'. The MCP server marks it with `destructiveHint`, so clients ask
before running it. Confirm with the user before you call it.

## Steps (what the tool does in the app)

1. Click menu 'Layer'
2. Click menu item 'Delete Layer'
3. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#104, L2#89, L2#47.
- Warning: DANGEROUS, not performed: Quit closes the application
- Warning: DANGEROUS, not performed: Send by Email sends content outside the sandbox
- Warning: DANGEROUS, not performed: Read Online opens an external browser page outside the sandbox
