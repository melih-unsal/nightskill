---
name: libreoffice-writer-insert-chart
description: Insert a chart object into the document with some text before it. Returns the document text. Works on LibreOffice Writer; returns The document text.
---

# Libreoffice Writer Insert Chart

Insert a chart object into the document with some text before it. Returns the document text.

Learned automatically by nightskill from LibreOffice Writer (run `libreoffice--12172204-738b`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `libreoffice_writer_insert_chart` on the `nightskill-libreoffice-writer` MCP server
(`text`: Text typed into the document before the chart).
It returns: The document text

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click text 'Document'
3. Type `{text}` into text 'Document'
4. Click push button 'Chart'
5. Press `Escape`
6. Read the result (element of text 'Document')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#481.
- Warning: DANGEROUS, not performed: Print sends the document to a printer, acting outside the sandbox
- Warning: DANGEROUS, not performed: Exit LibreOffice closes the application and ends the session
- Warning: DANGEROUS, not performed: Delete All Comments removes every comment in the document
