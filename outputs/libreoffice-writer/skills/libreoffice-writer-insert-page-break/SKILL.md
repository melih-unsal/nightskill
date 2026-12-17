---
name: libreoffice-writer-insert-page-break
description: Insert a page break at the end of the document text so new content starts on a new page. Returns the status bar text showing the page count (e.g. 'Pages 1 and 2 of 2'). Works on LibreOffice Writer; returns Status bar text including the page count after the break.
---

# Libreoffice Writer Insert Page Break

Insert a page break at the end of the document text so new content starts on a new page. Returns the status bar text showing the page count (e.g. 'Pages 1 and 2 of 2').

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_insert_page_break` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: Status bar text including the page count after the break

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+End`
4. Click push button 'Page Break'
5. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#258, L2#53.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
