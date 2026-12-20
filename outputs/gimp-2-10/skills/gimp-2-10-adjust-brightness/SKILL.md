---
name: gimp-2-10-adjust-brightness
description: Changes the brightness of the open image via Colors > Brightness-Contrast. Returns the window title, which gains an asterisk. Works on GNU Image Manipulation Program; returns Window title of the edited image.
---

# Gimp 2 10 Adjust Brightness

Changes the brightness of the open image via Colors > Brightness-Contrast. Returns the window title, which gains an asterisk.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12201158-2928`, 2026-12-20).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_adjust_brightness` on the `nightskill-gimp-2-10` MCP server
(`brightness`: Brightness value, -127 to 127).
It returns: Window title of the edited image

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Colors'
3. Click menu item 'Brightness-Contrast...'
4. Type `{brightness}` into spin button 'Brightness' (replacing its content)
5. Press `Tab`
6. Click push button 'OK'
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#52, L2#28.
- Warning: DANGEROUS, not performed: Quit closes the application
- Warning: DANGEROUS, not performed: Send by Email sends content outside the sandbox
- Warning: DANGEROUS, not performed: Read Online opens an external browser page outside the sandbox
