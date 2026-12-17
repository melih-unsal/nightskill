---
name: libreoffice-writer-move-cursor-to-end
description: Move the cursor to the end of the document and append the given text there. Returns the document text. Works on LibreOffice Writer; returns The document text after appending.
---

# Libreoffice Writer Move Cursor To End

Move the cursor to the end of the document and append the given text there. Returns the document text.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_move_cursor_to_end` on the `nightskill-libreoffice-writer` MCP server
(`text`: Text to append at the end of the document).
It returns: The document text after appending

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+End`
4. Type `{text}` into text 'Document'
5. Read the result (element of text 'Document')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#306, L2#268.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
