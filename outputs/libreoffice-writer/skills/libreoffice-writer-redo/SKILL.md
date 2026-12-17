---
name: libreoffice-writer-redo
description: Redo the most recently undone edit of the Writer document; returns the document text. Works on LibreOffice Writer; returns Document text after redo.
---

# Libreoffice Writer Redo

Redo the most recently undone edit of the Writer document; returns the document text.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_redo` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: Document text after redo

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click push button 'Redo'
3. Read the result (element of text 'Document')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#141.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
