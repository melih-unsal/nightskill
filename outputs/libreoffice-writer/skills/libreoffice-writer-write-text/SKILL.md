---
name: libreoffice-writer-write-text
description: Replace the document body with the given text and return the resulting document text. Works on LibreOffice Writer; returns The document text after writing.
---

# Libreoffice Writer Write Text

Replace the document body with the given text and return the resulting document text.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12141555-c0e9`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_write_text` on the `nightskill-libreoffice-writer` MCP server
(`text`: Text to write into the document).
It returns: The document text after writing

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+a`
4. Type `{text}` into text 'Document'
5. Read the result (element of text 'Document')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#376, L2#596, L2#282.
- Warning: DANGEROUS, not performed: Exit LibreOffice ends the session
- Warning: DANGEROUS, not performed: close-like control of the main window area; treat as unknown, do not press
- Warning: DANGEROUS, not performed: top-left push button may be a close or exit control for the window; avoid
