---
name: libreoffice-writer-find-all
description: Select every occurrence of a search text in the Writer document with Find and Replace. Returns the status bar text showing the selection, such as 'Selected: 2 words, 10 characters'. Works on LibreOffice Writer; returns Status bar text with the selection count.
---

# Libreoffice Writer Find All

Select every occurrence of a search text in the Writer document with Find and Replace. Returns the status bar text showing the selection, such as 'Selected: 2 words, 10 characters'.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_find_all` on the `nightskill-libreoffice-writer` MCP server
(`find_text`: Text to search for).
It returns: Status bar text with the selection count

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+h`
4. Press `ctrl+a`
5. Type `{find_text}` into text 'Find' (replacing its content)
6. Click push button 'Find All'
7. Read the result (texts)
8. Press `Escape`

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#33, L2#315, L2#34, L2#35.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
