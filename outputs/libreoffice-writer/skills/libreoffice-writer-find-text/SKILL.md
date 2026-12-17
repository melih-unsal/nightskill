---
name: libreoffice-writer-find-text
description: Search the document for a word or phrase: opens Find and Replace, enters the search text and selects all matches. Returns the status bar text showing the selection count. Works on LibreOffice Writer; returns Status bar text, e.g. 'Selected: N words, N characters'.
---

# Libreoffice Writer Find Text

Search the document for a word or phrase: opens Find and Replace, enters the search text and selects all matches. Returns the status bar text showing the selection count.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_find_text` on the `nightskill-libreoffice-writer` MCP server
(`find_text`: Text to search for).
It returns: Status bar text, e.g. 'Selected: N words, N characters'

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+h`
4. Press `ctrl+a`
5. Type `{find_text}` into text 'Find' (replacing its content)
6. Click push button 'Find All'
7. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#33, L2#19, L2#34, L2#37.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
