---
name: libreoffice-writer-open-autotext
description: Open the AutoText dialog listing stored AutoText entries, return the visible entries and close the dialog. Works on LibreOffice Writer; returns Names of the AutoText entries listed.
---

# Libreoffice Writer Open Autotext

Open the AutoText dialog listing stored AutoText entries, return the visible entries and close the dialog.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_open_autotext` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: Names of the AutoText entries listed

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Tools'
3. Click menu item 'AutoText...'
4. Read the result (items)
5. Click push button 'Close'

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
