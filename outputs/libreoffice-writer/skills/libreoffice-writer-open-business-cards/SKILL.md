---
name: libreoffice-writer-open-business-cards
description: Open the Business Cards dialog from File > New > Business Cards, read its visible text, then close it with Cancel. Works on LibreOffice Writer; returns visible text of the Business Cards dialog.
---

# Libreoffice Writer Open Business Cards

Open the Business Cards dialog from File > New > Business Cards, read its visible text, then close it with Cancel.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_open_business_cards` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: visible text of the Business Cards dialog

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu 'New'
4. Click menu item 'Business Cards'
5. Read the result (texts)
6. Click push button 'Cancel'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
