---
name: gimp-2-10-choose-text-color
description: Sets the text tool color from an HTML notation value such as ff0000 in the Text Color dialog. Returns the HTML notation shown in the dialog before it is confirmed. Works on GNU Image Manipulation Program; returns HTML notation value chosen.
---

# Gimp 2 10 Choose Text Color

Sets the text tool color from an HTML notation value such as ff0000 in the Text Color dialog. Returns the HTML notation shown in the dialog before it is confirmed.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_choose_text_color` on the `nightskill-gimp-2-10` MCP server
(`html_notation`: Hex color without #, e.g. ff0000).
It returns: HTML notation value chosen

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu item 'New...'
4. Click push button 'OK'
5. Press `t`
6. Wait 0.5 s
7. Click push button 'Color'
8. Type `{html_notation}` into text 'HTML notation' (replacing its content)
9. Press `Return`
10. Read the result (element of text 'HTML notation')
11. Click push button 'OK'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
