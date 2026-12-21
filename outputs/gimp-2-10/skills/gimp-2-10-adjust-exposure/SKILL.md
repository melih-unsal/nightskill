---
name: gimp-2-10-adjust-exposure
description: Brightens or darkens the active layer by stops and sets the black level. Returns the visible text after applying. Works on GNU Image Manipulation Program; returns Visible text after applying the change.
---

# Gimp 2 10 Adjust Exposure

Brightens or darkens the active layer by stops and sets the black level. Returns the visible text after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_adjust_exposure` on the `nightskill-gimp-2-10` MCP server
(`black_level`: Black level, e.g. 0.02; `exposure`: Exposure in stops, e.g. 0.5).
It returns: Visible text after applying the change.

## Steps (what the tool does in the app)

1. Click menu 'Colors'
2. Click menu item 'Exposure...'
3. Type `{black_level}` into spin button 'Adjust the black level' (replacing its content)
4. Press `Tab`
5. Type `{exposure}` into spin button 'Relative brightness change in stops' (replacing its content)
6. Press `Tab`
7. Click push button 'OK'
8. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
