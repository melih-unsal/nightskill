---
name: libreoffice-writer-update-selected-style
description: Type text, select it and update the selected paragraph style from it. Returns the document text. Works on LibreOffice Writer; returns The document text.
---

# Libreoffice Writer Update Selected Style

Type text, select it and update the selected paragraph style from it. Returns the document text.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_update_selected_style` on the `nightskill-libreoffice-writer` MCP server
(`text`: Text to write).
It returns: The document text

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Type `{text}` into text 'Document'
4. Press `ctrl+a`
5. Click menu 'Styles'
6. Click menu item 'Update Selected Style'
7. Read the result (element of text 'Document')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#268.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
