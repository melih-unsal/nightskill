---
name: gimp-2-10-destripe
description: Removes vertical streaks from the active layer with the Destripe filter. Returns the window title after applying. Works on GNU Image Manipulation Program; returns Window title after applying.
---

# Gimp 2 10 Destripe

Removes vertical streaks from the active layer with the Destripe filter. Returns the window title after applying.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10+gimp-2-10-12211545-24ab`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_destripe` on the `nightskill-gimp-2-10` MCP server
(`width`: Stripe width).
It returns: Window title after applying

## Steps (what the tool does in the app)

1. Click menu 'Filters'
2. Click menu 'Enhance'
3. Click menu item 'Destripe...'
4. Type `{width}` into spin button 'Width' (replacing its content)
5. Press `Tab`
6. Click push button 'OK'
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#661.
