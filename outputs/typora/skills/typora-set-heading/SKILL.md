---
name: typora-set-heading
description: Sets the paragraph at the cursor to a heading of the given level, from 1 to 6. Call it after typora_append_paragraph or on a paragraph the person named. Returns 'checked' when the chosen heading level is ticked in the Paragraph menu. Works on Typora; returns 'checked' when the chosen heading level is ticked in the Paragraph menu.
---

# Typora Set Heading

Sets the paragraph at the cursor to a heading of the given level, from 1 to 6. Call it after typora_append_paragraph or on a paragraph the person named. Returns 'checked' when the chosen heading level is ticked in the Paragraph menu.

Learned automatically by nightskill from Typora (run `typora-12310324-3594`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `typora_set_heading` on the `nightskill-typora` MCP server
(`level`: heading level from 1 to 6).
It returns: 'checked' when the chosen heading level is ticked in the Paragraph menu

## Steps (what the tool does in the app)

1. Click push button 'Paragraph'
2. Click check menu item 'Heading {level} Ctrl+{level}'
3. Read the result (state of check menu item 'Heading {level} Ctrl+{level}')
4. Press `Escape`

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### typora_append_paragraph -> typora_set_heading

1. `typora_append_paragraph` (Adds a paragraph with the given text at the end of the open document): leaves the app ready for `typora_set_heading`.
2. `typora_set_heading` (Sets the paragraph at the cursor to a heading of the given level, from 1 to 6): returns 'checked' when the chosen heading level is ticked in the Paragraph menu.

Example, with the arguments of the test that passed:

```
typora_append_paragraph(text="Test heading line")
typora_set_heading(level=2)  # returns "checked"
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#7, L2#18, L2#33, L2#44, L2#68.
- Warning: DANGEROUS, not performed: Buy License leads to a purchase and is forbidden by the user's rules
- Warning: DANGEROUS, not performed: Print sends the document to a printer outside the sandbox
