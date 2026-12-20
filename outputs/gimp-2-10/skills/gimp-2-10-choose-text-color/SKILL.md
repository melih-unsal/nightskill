---
name: gimp-2-10-choose-text-color
description: Sets the text tool color from an HTML notation value such as ff0000 in the Text Color dialog. Returns the HTML notation shown in the dialog before it is confirmed. Works on GNU Image Manipulation Program; returns HTML notation value chosen.
---

# Gimp 2 10 Choose Text Color

Sets the text tool color from an HTML notation value such as ff0000 in the Text Color dialog. Returns the HTML notation shown in the dialog before it is confirmed.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12201158-2928`, 2026-12-20).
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
5. Click push button 'Color'
6. Type `{html_notation}` into text 'HTML notation' (replacing its content)
7. Press `Return`
8. Read the result (element of text 'HTML notation')
9. Click push button 'OK'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Quit closes the application
- Warning: DANGEROUS, not performed: Send by Email sends content outside the sandbox
- Warning: DANGEROUS, not performed: Read Online opens an external browser page outside the sandbox
