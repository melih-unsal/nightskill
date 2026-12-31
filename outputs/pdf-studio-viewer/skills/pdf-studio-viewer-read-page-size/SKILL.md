---
name: pdf-studio-viewer-read-page-size
description: Reads the page size of the open PDF as shown in the viewer's status bar, such as 8.26 x 11.69 in. Returns the size text; call pdf_studio_viewer_open_pdf first when the document is not the one open. Works on PDF Studio Viewer; returns The visible text of the viewer, which holds the page size in inches as '<width> x <height> in' (for example '8.26 x 11.69 in' for invoice.pdf).
---

# Pdf Studio Viewer Read Page Size

Reads the page size of the open PDF as shown in the viewer's status bar, such as 8.26 x 11.69 in. Returns the size text; call pdf_studio_viewer_open_pdf first when the document is not the one open.

Learned automatically by nightskill from PDF Studio Viewer (run `pdf-studio-v-12310509-9140`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `pdf_studio_viewer_read_page_size` on the `nightskill-pdf-studio-viewer` MCP server
(no arguments).
It returns: The visible text of the viewer, which holds the page size in inches as '<width> x <height> in' (for example '8.26 x 11.69 in' for invoice.pdf).

## Steps (what the tool does in the app)

1. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#44, L2#56, L2#45, L2#57, L2#2, L2#19.
- Warning: DANGEROUS, not performed: Exit ends the session
- Warning: DANGEROUS, not performed: Send sends the document outside the sandbox
