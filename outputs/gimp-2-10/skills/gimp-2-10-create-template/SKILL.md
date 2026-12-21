---
name: gimp-2-10-create-template
description: Saves the open image's settings as a new image template with a given name. Returns the visible text after the dialog closes. Works on GNU Image Manipulation Program; returns visible text after the template is created.
---

# Gimp 2 10 Create Template

Saves the open image's settings as a new image template with a given name. Returns the visible text after the dialog closes.

Learned automatically by nightskill from GNU Image Manipulation Program (run `gimp-2-10-12210053-4c10`, 2026-12-21).
Status: **verified** (generated tests passed against a fresh app instance).
## Fastest way: the MCP tool

Call `gimp_2_10_create_template` on the `nightskill-gimp-2-10` MCP server
(`template_name`: Name of the new template).
It returns: visible text after the template is created

## Steps (what the tool does in the app)

1. Press `Escape`
2. Click menu 'File'
3. Click menu item 'Create Template...'
4. Type `{template_name}` into text '' (replacing its content)
5. Click push button 'OK'
6. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#2.
- Warning: DANGEROUS, not performed: Quit ends the session
- Warning: DANGEROUS, not performed: Send by Email... sends content to other people
- Warning: DANGEROUS, not performed: Remove all operations from the undo history clears undo for the session
