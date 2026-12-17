---
name: espocrm-list-cases
description: Open the Cases list and return the case rows (name, number, status, priority, account). Works on EspoCRM; returns Rows of the Cases list.
---

# Espocrm List Cases

Open the Cases list and return the case rows (name, number, status, priority, account).

Learned automatically by nightskill from EspoCRM (run `espocrm-12171951-629d`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `espocrm_list_cases` on the `nightskill-espocrm` MCP server
(no arguments).
It returns: Rows of the Cases list

## Steps (what the tool does in the app)

1. Click link 'Cases'
2. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#37, L2#54.
- Warning: DANGEROUS, not performed: Create Account starts a new record; not part of this read-only task
- Warning: DANGEROUS, not performed: Compose Email could send mail outside the sandbox if submitted
- Warning: DANGEROUS, not performed: Compose opens a mail composer that can send mail outside the sandbox
