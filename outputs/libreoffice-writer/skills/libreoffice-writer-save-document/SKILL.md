---
name: libreoffice-writer-save-document
description: Save the document under a file name via the Save As dialog in ODF Text Document (.odt) format. Returns the window title after saving. Works on LibreOffice Writer; returns Window title of the document.
---

# Libreoffice Writer Save Document

Save the document under a file name via the Save As dialog in ODF Text Document (.odt) format. Returns the window title after saving.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_save_document` on the `nightskill-libreoffice-writer` MCP server
(`file_name`: File name to save as).
It returns: Window title of the document

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Press `ctrl+shift+s`
4. Type `{file_name}` into text 'Name' (replacing its content)
5. Press `Return`
6. Wait 2.0 s
7. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#11, L2#15, L2#6, L2#133.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
