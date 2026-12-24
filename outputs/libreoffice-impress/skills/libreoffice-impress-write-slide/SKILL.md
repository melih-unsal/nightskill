---
name: libreoffice-impress-write-slide
description: Sets the title and the text of the open slide in LibreOffice Impress, with one line per item in the text. Returns the slide with the given title and text lines. Works on LibreOffice Impress; returns what the app shows after the last step.
---

# Libreoffice Impress Write Slide

Sets the title and the text of the open slide in LibreOffice Impress, with one line per item in the text. Returns the slide with the given title and text lines.

An agent did this task once in LibreOffice Impress, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `libreoffice_impress_write_slide` on the `nightskill-libreoffice-impress` MCP server
(`title`: the slide title (for example Spending in 2023); `text_lines`: the items for the text, one per line (for example Rent
Car
Food)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click text 'PresentationTitle': select the title placeholder
2. Type `{title}` into text 'PresentationTitle' (replacing its content): type the slide title
3. Click text 'PresentationSubtitle': select the subtitle text placeholder
4. Type `{text_lines}` into text 'PresentationSubtitle' (replacing its content): type the items, one per line
5. Read the result (fields)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### libreoffice_impress_write_slide -> libreoffice_impress_add_slide

1. `libreoffice_impress_write_slide` (Sets the title and the text of the open slide in LibreOffice Impress, with one line per item in t...): leaves the app ready for `libreoffice_impress_add_slide`.
2. `libreoffice_impress_add_slide` (Adds a new slide after the current one in the open presentation and writes a title and a body tex...): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
libreoffice_impress_write_slide(title="Spending in 2023", text_lines="Rent\nCar\nFood")
libreoffice_impress_add_slide(title="Next steps", text="Cook at home")  # shows "Cook at home"
```

### libreoffice_impress_write_slide -> libreoffice_impress_export_pdf

1. `libreoffice_impress_write_slide` (Sets the title and the text of the open slide in LibreOffice Impress, with one line per item in t...): leaves the app ready for `libreoffice_impress_export_pdf`.
2. `libreoffice_impress_export_pdf` (Exports the open presentation as a PDF file at a path the user gives): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
libreoffice_impress_write_slide(title="Spending in 2023", text_lines="Rent\nCar\nFood")
libreoffice_impress_export_pdf(file_path="/tmp/slides.pdf")
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
