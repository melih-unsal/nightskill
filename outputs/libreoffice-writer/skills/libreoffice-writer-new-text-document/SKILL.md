---
name: libreoffice-writer-new-text-document
description: Create a new blank Writer text document via File > New > Text Document. Returns the window title of the new document. Works on LibreOffice Writer; returns the window title of the new document.
---

# Libreoffice Writer New Text Document

Create a new blank Writer text document via File > New > Text Document. Returns the window title of the new document.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_new_text_document` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: the window title of the new document

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu 'New'
4. Click menu item 'Text Document'
5. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
