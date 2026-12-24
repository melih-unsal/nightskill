---
name: libreoffice-impress-add-slide
description: Adds a new slide after the current one in the open presentation and writes a title and a body text into it. Returns the presentation with the new slide added at the end of the current position, showing the given title and text. Works on LibreOffice Impress; returns what the app shows after the last step.
---

# Libreoffice Impress Add Slide

Adds a new slide after the current one in the open presentation and writes a title and a body text into it. Returns the presentation with the new slide added at the end of the current position, showing the given title and text.

An agent did this task once in LibreOffice Impress, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `libreoffice_impress_add_slide` on the `nightskill-libreoffice-impress` MCP server
(`title`: the title of the new slide (for example Next steps); `text`: the text of the new slide's outliner (for example Cook at home)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click push button 'New Slide': adds a new slide after the current one
2. Type `{title}` into text 'PresentationTitle' (replacing its content): writes the title into the new slide's title placeholder
3. Type `{text}` into text 'PresentationOutliner' (replacing its content): writes the text into the new slide's outliner
4. Read the result (fields)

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

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
