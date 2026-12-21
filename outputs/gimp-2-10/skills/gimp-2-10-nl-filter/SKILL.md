---
name: gimp-2-10-nl-filter
description: Reduces noise on the active layer with the NL Filter. Returns the window title after applying. Works on GNU Image Manipulation Program; returns Window title after applying.
---

# Gimp 2 10 Nl Filter

Reduces noise on the active layer with the NL Filter. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_nl_filter` on the `nightskill-gimp-2-10` MCP server
(`method`: Filtering method; `radius`: Radius; `alpha`: Alpha).
It returns: Window title after applying

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Enhance'
3. Click menu item 'NL Filter...'
4. Click radio button '{method}'
5. Type `{radius}` into spin button 'Radius' (replacing its content)
6. Press `Tab`
7. Type `{alpha}` into spin button 'Alpha' (replacing its content)
8. Press `Tab`
9. Click push button 'OK'
10. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
