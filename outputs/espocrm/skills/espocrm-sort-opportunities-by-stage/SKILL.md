---
name: espocrm-sort-opportunities-by-stage
description: Open the Opportunities list in List view, sort by Stage, and return the rows in stage order. Works on EspoCRM; returns Opportunity rows sorted by stage.
---

# Espocrm Sort Opportunities By Stage

Open the Opportunities list in List view, sort by Stage, and return the rows in stage order.

Learned automatically by nightskill from EspoCRM (run `espocrm-12171951-629d`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `espocrm_sort_opportunities_by_stage` on the `nightskill-espocrm` MCP server
(no arguments).
It returns: Opportunity rows sorted by stage

## Steps (what the tool does in the app)

1. Click link 'Opportunities'
2. Click button 'List'
3. Click button 'Stage'
4. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#10, L2#8.
- Warning: DANGEROUS, not performed: Create Account starts a new record; not part of this read-only task
- Warning: DANGEROUS, not performed: Compose Email could send mail outside the sandbox if submitted
- Warning: DANGEROUS, not performed: Compose opens a mail composer that can send mail outside the sandbox
