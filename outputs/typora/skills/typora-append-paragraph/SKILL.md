---
name: typora-append-paragraph
description: Adds a paragraph with the given text at the end of the open document. Returns the document text with the new paragraph. Works on Typora; returns All visible text of the document, including the new paragraph at its end.
---

# Typora Append Paragraph

Adds a paragraph with the given text at the end of the open document. Returns the document text with the new paragraph.

Learned automatically by nightskill from Typora (run `typora-12310324-3594`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `typora_append_paragraph` on the `nightskill-typora` MCP server
(`text`: Text of the new paragraph).
It returns: All visible text of the document, including the new paragraph at its end.

## Steps (what the tool does in the app)

1. Press `ctrl+End`
2. Press `Return`
3. Type `{text}` into list item
4. Read the result (texts)

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

### typora_append_paragraph -> typora_replace_text

1. `typora_append_paragraph` (Adds a paragraph with the given text at the end of the open document): leaves the app ready for `typora_replace_text`.
2. `typora_replace_text` (Replaces the text of the open document: every place where search_text stands is changed to replac...): returns The visible text of the document after the replacement, with the replaced text in it.

Example, with the arguments of the test that passed:

```
typora_append_paragraph(text="Test milk line")
typora_replace_text(search_text="milk", replacement_text="oat milk")  # shows "oat milk"
```

### typora_append_paragraph -> typora_replace_text

1. `typora_append_paragraph` (Adds a paragraph with the given text at the end of the open document): leaves the app ready for `typora_replace_text`.
2. `typora_replace_text` (Replaces every occurrence of a text in the open document with another text, using the Find and Re...): returns The visible text of the document after the replace, where the replaced words show in place of the searched ones.

Example, with the arguments of the test that passed:

```
typora_append_paragraph(text="apple banana apple")
typora_replace_text(search_text="apple", replacement_text="pear")  # shows "pear banana pear"
```

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#8, L2#9, L2#10, L2#2, L2#4.
- Warning: DANGEROUS, not performed: Buy License leads to a purchase and is forbidden by the user's rules
- Warning: DANGEROUS, not performed: Print sends the document to a printer outside the sandbox
