---
name: typora-read-document
description: Reads the text of the open Typora document. Returns the visible text of the editor. Works on Typora; returns The visible text of the open document.
---

# Typora Read Document

Reads the text of the open Typora document. Returns the visible text of the editor.

Learned automatically by nightskill from Typora (run `typora-12310324-3594`, 2026-12-31).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `typora_read_document` on the `nightskill-typora` MCP server
(no arguments).
It returns: The visible text of the open document.

## Steps (what the tool does in the app)

1. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#43, L2#78.
- Warning: DANGEROUS, not performed: Buy License leads to a purchase and is forbidden by the user's rules
- Warning: DANGEROUS, not performed: Print sends the document to a printer outside the sandbox
