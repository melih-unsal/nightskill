---
name: pdf-studio-viewer-go-to-page
description: Moves the view of the open PDF to the given page by typing its number into the Page Number field. Returns the page counter text, such as '2 of 3', so the agent can confirm which page is shown. Works on PDF Studio Viewer; returns All visible text of the viewer, including the page counter that shows the current page and the page count, such as '2 of 3'.
---

# Pdf Studio Viewer Go To Page

Moves the view of the open PDF to the given page by typing its number into the Page Number field. Returns the page counter text, such as '2 of 3', so the agent can confirm which page is shown.

Learned automatically by nightskill from PDF Studio Viewer (run `pdf-studio-v-12310509-9140`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `pdf_studio_viewer_go_to_page` on the `nightskill-pdf-studio-viewer` MCP server
(`page_number`: the page number to show, e.g. 2 for the second page of the document).
It returns: All visible text of the viewer, including the page counter that shows the current page and the page count, such as '2 of 3'.

## Steps (what the tool does in the app)

1. Type `{page_number}` into text 'Page Number' (replacing its content)
2. Press `Return`
3. Read the result (element of text 'Page Number')

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#6, L2#17, L2#73.
- Warning: DANGEROUS, not performed: Exit ends the session
- Warning: DANGEROUS, not performed: Send sends the document outside the sandbox
