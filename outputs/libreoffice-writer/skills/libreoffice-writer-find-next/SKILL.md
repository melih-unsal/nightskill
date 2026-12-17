---
name: libreoffice-writer-find-next
description: Find the next occurrence of a search text in the Writer document and select it. Returns the status bar text, which shows 'Selected: ...' when a match was found. Works on LibreOffice Writer; returns Status bar text including the selection count of the found match.
---

# Libreoffice Writer Find Next

Find the next occurrence of a search text in the Writer document and select it. Returns the status bar text, which shows 'Selected: ...' when a match was found.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_find_next` on the `nightskill-libreoffice-writer` MCP server
(`find_text`: Text to search for).
It returns: Status bar text including the selection count of the found match

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+h`
4. Click text 'Find'
5. Press `ctrl+a`
6. Type `{find_text}` into text 'Find'
7. Click push button 'Find Next'
8. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#33, L2#19, L2#34, L2#58.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
