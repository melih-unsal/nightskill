---
name: espocrm-sort-cases-by-priority
description: Open the Cases list, sort by Priority, and return the case rows in that order. Works on EspoCRM; returns Case rows sorted by priority.
---

# Espocrm Sort Cases By Priority

Open the Cases list, sort by Priority, and return the case rows in that order.

Learned automatically by nightskill from EspoCRM (run `espocrm-12171951-629d`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `espocrm_sort_cases_by_priority` on the `nightskill-espocrm` MCP server
(no arguments).
It returns: Case rows sorted by priority

## Steps (what the tool does in the app)

1. Click link 'Cases'
2. Click button 'Priority'
3. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#37.
- Warning: DANGEROUS, not performed: Create Account starts a new record; not part of this read-only task
- Warning: DANGEROUS, not performed: Compose Email could send mail outside the sandbox if submitted
- Warning: DANGEROUS, not performed: Compose opens a mail composer that can send mail outside the sandbox
