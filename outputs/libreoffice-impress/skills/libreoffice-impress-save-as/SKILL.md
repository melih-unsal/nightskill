---
name: libreoffice-impress-save-as
description: Saves the open presentation under a given file path as an ODP file, using File, Save As. Returns the presentation saved at that path, with its window titled with the file name. Works on LibreOffice Impress; returns what the app shows after the last step.
---

# Libreoffice Impress Save As

Saves the open presentation under a given file path as an ODP file, using File, Save As. Returns the presentation saved at that path, with its window titled with the file name.

An agent did this task once in LibreOffice Impress, and nightskill made it a tool with `nightskill teach` (2026-12-24).
Status: **verified** (it passed its tests on a fresh copy of the app, with the values that were shown and with other ones).

## Fastest way: the MCP tool

Call `libreoffice_impress_save_as` on the `nightskill-libreoffice-impress` MCP server
(`path`: full file path to save the presentation to (for example /tmp/slides.odp)).
It returns: what the app shows after the last step

## Plan (what the tool does in the app, in this order)

1. Click menu 'File': open the File menu to find Save As
2. Click menu item 'Save As...': open the Save As dialog
3. Type `{path}` into text 'Name' (replacing its content): enter the full path as the file name
4. Click push button 'Save': save the presentation to the path, confirming the dialog
5. Read the result (window)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### libreoffice_impress_write_slide -> libreoffice_impress_save_as

1. `libreoffice_impress_write_slide` (Sets the title and the text of the open slide in LibreOffice Impress, with one line per item in t...): leaves the app ready for `libreoffice_impress_save_as`.
2. `libreoffice_impress_save_as` (Saves the open presentation under a given file path as an ODP file, using File, Save As): returns what the app shows after the last step.

Example, with the arguments of the test that passed:

```
libreoffice_impress_write_slide(title="Spending in 2023", text_lines="Rent\nCar\nFood")
libreoffice_impress_save_as(path="/tmp/slides.odp")  # shows "slides.odp \u2014 LibreOffice Impress"
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
