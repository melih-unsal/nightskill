---
name: espocrm-list-leads
description: Open the Leads list and return its rows (name, status, email, assigned user, created at). Works on EspoCRM; returns Lead rows as JSON records.
---

# Espocrm List Leads

Open the Leads list and return its rows (name, status, email, assigned user, created at).

Learned automatically by nightskill from EspoCRM (run `espocrm-12171951-629d`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `espocrm_list_leads` on the `nightskill-espocrm` MCP server
(no arguments).
It returns: Lead rows as JSON records

## Steps (what the tool does in the app)

1. Click link 'Leads'
2. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#14, L2#16.
- Warning: DANGEROUS, not performed: Create Account starts a new record; not part of this read-only task
- Warning: DANGEROUS, not performed: Compose Email could send mail outside the sandbox if submitted
- Warning: DANGEROUS, not performed: Compose opens a mail composer that can send mail outside the sandbox
