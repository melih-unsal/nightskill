---
name: libreoffice-writer-insert-footnote
description: Insert a footnote at the cursor position of the document. Returns the visible text, whose status bar shows the footnote added. Works on LibreOffice Writer; returns Visible text including status bar counts.
---

# Libreoffice Writer Insert Footnote

Insert a footnote at the cursor position of the document. Returns the visible text, whose status bar shows the footnote added.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_insert_footnote` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: Visible text including status bar counts

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Click push button 'Footnote'
4. Wait 1.0 s
5. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
