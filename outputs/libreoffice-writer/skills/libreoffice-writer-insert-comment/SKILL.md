---
name: libreoffice-writer-insert-comment
description: Insert a comment at the cursor position of the Writer document. Returns the visible text of the window. Works on LibreOffice Writer; returns visible text of the window after the comment is inserted.
---

# Libreoffice Writer Insert Comment

Insert a comment at the cursor position of the Writer document. Returns the visible text of the window.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_insert_comment` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: visible text of the window after the comment is inserted

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click push button 'Comment'
3. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
