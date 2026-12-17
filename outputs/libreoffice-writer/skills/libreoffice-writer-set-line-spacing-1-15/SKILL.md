---
name: libreoffice-writer-set-line-spacing-1-15
description: Set the line spacing of all document text to 1.15 lines. Returns the status bar text of the document. Works on LibreOffice Writer; returns visible text of the window including the word count.
---

# Libreoffice Writer Set Line Spacing 1 15

Set the line spacing of all document text to 1.15 lines. Returns the status bar text of the document.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_set_line_spacing_1_15` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: visible text of the window including the word count

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+a`
4. Click menu 'Format'
5. Click menu 'Spacing'
6. Click check menu item 'Line Spacing: 1.15'
7. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
