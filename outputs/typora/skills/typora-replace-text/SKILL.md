---
name: typora-replace-text
description: Replaces every occurrence of a text in the open document with another text, using the Find and Replace bar. Returns the document text after the replace, so the replaced words can be checked. Works on Typora; returns The visible text of the document after the replace, where the replaced words show in place of the searched ones.
---

# Typora Replace Text

Replaces every occurrence of a text in the open document with another text, using the Find and Replace bar. Returns the document text after the replace, so the replaced words can be checked.

Learned automatically by nightskill from Typora (run `typora-12310324-3594`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `typora_replace_text` on the `nightskill-typora` MCP server
(`search_text`: text to find in the document; `replacement_text`: text that replaces every occurrence).
It returns: The visible text of the document after the replace, where the replaced words show in place of the searched ones.

## Steps (what the tool does in the app)

1. Press `ctrl+h`
2. Type `{search_text}` into entry 'search text' (replacing its content)
3. Type `{replacement_text}` into entry 'replace with' (replacing its content)
4. Click push button 'All'
5. Wait 1.0 s
6. Read the result (texts)
7. Press `Escape`

## Common workflows

Passing tests ran these tools in this order, each on what the step before left in the app.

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
- Evidence: memory items L2#2, L2#29, L2#48, L2#30, L2#52, L2#42, L2#3.
- Warning: DANGEROUS, not performed: Buy License leads to a purchase and is forbidden by the user's rules
- Warning: DANGEROUS, not performed: Print sends the document to a printer outside the sandbox
