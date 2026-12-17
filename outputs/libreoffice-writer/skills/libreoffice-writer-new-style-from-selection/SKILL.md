---
name: libreoffice-writer-new-style-from-selection
description: Create a new paragraph style named style_name from the selected text. Returns the visible text afterwards. Works on LibreOffice Writer; returns visible text after creating the style.
---

# Libreoffice Writer New Style From Selection

Create a new paragraph style named style_name from the selected text. Returns the visible text afterwards.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_new_style_from_selection` on the `nightskill-libreoffice-writer` MCP server
(`style_name`: name of the new style).
It returns: visible text after creating the style

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+a`
4. Click menu 'Styles'
5. Click menu item 'New Style from Selection'
6. Type `{style_name}` into text 'Style name' (replacing its content)
7. Press `Return`
8. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
