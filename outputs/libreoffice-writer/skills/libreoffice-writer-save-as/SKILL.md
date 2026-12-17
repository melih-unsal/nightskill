---
name: libreoffice-writer-save-as
description: Save the current Writer document under a file name via the Save dialog (File > Save As). Returns the document window title, which then contains the new file name. Works on LibreOffice Writer; returns Window title of the document, containing the saved file name.
---

# Libreoffice Writer Save As

Save the current Writer document under a file name via the Save dialog (File > Save As). Returns the document window title, which then contains the new file name.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_save_as` on the `nightskill-libreoffice-writer` MCP server
(`file_name`: File name without extension, e.g. test_doc).
It returns: Window title of the document, containing the saved file name

## Steps (what the tool does in the app)

1. Press `Escape`
2. Press `Escape`
3. Click menu 'File'
4. Click menu item 'Save As...'
5. Wait 2.0 s
6. Type `{file_name}` into text 'Name' (replacing its content)
7. Press `Return`
8. Wait 2.0 s
9. Press `Return`
10. Wait 2.0 s
11. Read the result (window)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#11, L2#316, L2#244.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
