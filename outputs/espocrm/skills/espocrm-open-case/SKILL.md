---
name: espocrm-open-case
description: Open a case's detail view from the Cases list by its name and return its fields (status, account, priority, description). Works on EspoCRM; returns Case detail fields as JSON.
---

# Espocrm Open Case

Open a case's detail view from the Cases list by its name and return its fields (status, account, priority, description).

Learned automatically by nightskill from EspoCRM (run `espocrm-12171951-629d`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `espocrm_open_case` on the `nightskill-espocrm` MCP server
(`case_name`: Exact case name, e.g. Slow dashboard).
It returns: Case detail fields as JSON

## Steps (what the tool does in the app)

1. Click link 'Cases'
2. Click link '{case_name}'
3. Read the result (fields)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#25, L2#28, L2#39.
- Warning: DANGEROUS, not performed: Create Account starts a new record; not part of this read-only task
- Warning: DANGEROUS, not performed: Compose Email could send mail outside the sandbox if submitted
- Warning: DANGEROUS, not performed: Compose opens a mail composer that can send mail outside the sandbox
