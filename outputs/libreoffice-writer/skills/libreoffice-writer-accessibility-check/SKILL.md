---
name: libreoffice-writer-accessibility-check
description: Run Tools > Accessibility Check and return the issues listed in the sidebar. Works on LibreOffice Writer; returns Visible text including the accessibility issues.
---

# Libreoffice Writer Accessibility Check

Run Tools > Accessibility Check and return the issues listed in the sidebar.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_accessibility_check` on the `nightskill-libreoffice-writer` MCP server
(no arguments).
It returns: Visible text including the accessibility issues.

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'Tools'
3. Click menu item 'Accessibility Check...'
4. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items -.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
