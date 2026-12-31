---
name: typora-word-count
description: Shows the word count of the open document in the word count popover and returns it. Returns the count with its label, for example '16 Words'. Works on Typora; returns The word count of the document as shown in the popover, such as '16 Words'.
---

# Typora Word Count

Shows the word count of the open document in the word count popover and returns it. Returns the count with its label, for example '16 Words'.

Learned automatically by nightskill from Typora (run `typora-12310324-3594`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `typora_word_count` on the `nightskill-typora` MCP server
(no arguments).
It returns: The word count of the document as shown in the popover, such as '16 Words'.

## Steps (what the tool does in the app)

1. Click push button 'View'
2. Click menu item 'Toggle Word Count Popover'
3. Wait 1.0 s
4. Read the result (drawn)
5. Press `Escape`

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### typora_append_paragraph -> typora_word_count

1. `typora_append_paragraph` (Adds a paragraph with the given text at the end of the open document): leaves the app ready for `typora_word_count`.
2. `typora_word_count` (Shows the word count of the open document in the word count popover and returns it): returns The word count of the document as shown in the popover, such as '16 Words'.

Example, with the arguments of the test that passed:

```
typora_append_paragraph(text="alpha beta gamma delta epsilon")
typora_word_count()  # shows "16 Words"
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#70.
- Warning: DANGEROUS, not performed: Buy License leads to a purchase and is forbidden by the user's rules
- Warning: DANGEROUS, not performed: Print sends the document to a printer outside the sandbox
