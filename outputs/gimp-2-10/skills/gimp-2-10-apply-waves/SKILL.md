---
name: gimp-2-10-apply-waves
description: Applies a wave distortion to the active layer with a chosen amplitude and period. Returns the visible text after the filter is applied. Works on GNU Image Manipulation Program; returns Visible text after applying the filter.
---

# Gimp 2 10 Apply Waves

Applies a wave distortion to the active layer with a chosen amplitude and period. Returns the visible text after the filter is applied.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_apply_waves` on the `nightskill-gimp-2-10` MCP server
(`amplitude`: Amplitude of the ripple, e.g. 25; `period`: Period (wavelength), e.g. 100).
It returns: Visible text after applying the filter

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Distorts'
3. Click menu item 'Waves...'
4. Type `{amplitude}` into spin button 'Amplitude of the ripple' (replacing its content)
5. Type `{period}` into spin button 'Period (wavelength) of the ripple' (replacing its content)
6. Press `Tab`
7. Click push button 'OK'
8. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#401.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
