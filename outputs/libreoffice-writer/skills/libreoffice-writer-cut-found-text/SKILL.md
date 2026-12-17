---
name: libreoffice-writer-cut-found-text
description: Find a word or phrase in the Writer document and cut every match out of it; returns the remaining document text. Works on LibreOffice Writer; returns Document text after the cut.
---

# Libreoffice Writer Cut Found Text

Find a word or phrase in the Writer document and cut every match out of it; returns the remaining document text.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_cut_found_text` on the `nightskill-libreoffice-writer` MCP server
(`find_text`: Text to find and cut, e.g. 'hello').
It returns: Document text after the cut

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+h`
4. Click text 'Find'
5. Press `ctrl+a`
6. Type `{find_text}` into text 'Find' (replacing its content)
7. Click push button 'Find All'
8. Click push button 'Close'
9. Click push button 'Cut'
10. Read the result (element of text 'Document')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#10, L2#33.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
