---
name: libreoffice-writer-undo
description: Revert the most recent edit of the Writer document with ctrl+z. Returns the document text after the undo. Works on LibreOffice Writer; returns The document text after undoing the last edit.
---

# Libreoffice Writer Undo

Revert the most recent edit of the Writer document with ctrl+z. Returns the document text after the undo.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_undo` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: The document text after undoing the last edit

## Steps (what the tool does in the app)

1. Click text 'Document'
2. Press `ctrl+z`
3. Read the result (element of text 'Document')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
