---
name: libreoffice-writer-insert-endnote
description: Inserts an endnote at the cursor of the document. Returns the visible text. Works on LibreOffice Writer; returns Visible text after inserting the endnote.
---

# Libreoffice Writer Insert Endnote

Inserts an endnote at the cursor of the document. Returns the visible text.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_insert_endnote` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: Visible text after inserting the endnote

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Click push button 'Endnote'
4. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#283.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
