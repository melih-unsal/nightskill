---
name: libreoffice-writer-write-text
description: Write text into the Writer document body, replacing any existing content. Returns the document text. Works on LibreOffice Writer; returns The document text after writing.
---

# Libreoffice Writer Write Text

Write text into the Writer document body, replacing any existing content. Returns the document text.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_write_text` on the `nightskill-libreoffice-writer` MCP server
(`text`: Text to write).
It returns: The document text after writing

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+a`
4. Press `Delete`
5. Type `{text}` into text 'Document'
6. Read the result (element of text 'Document')
7. Read the result (element of text 'Document')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#283, L2#202, L2#268.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
