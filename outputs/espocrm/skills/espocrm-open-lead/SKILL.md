---
name: espocrm-open-lead
description: Open a lead from the Leads list by name and return its detail fields. Works on EspoCRM; returns Lead detail fields (name, email, status).
---

# Espocrm Open Lead

Open a lead from the Leads list by name and return its detail fields.

Learned automatically by nightskill from EspoCRM (run `espocrm-12171951-629d`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `espocrm_open_lead` on the `nightskill-espocrm` MCP server
(`lead_name`: Lead name as in the list, e.g. 'Test Lead').
It returns: Lead detail fields (name, email, status)

## Steps (what the tool does in the app)

1. Click link 'Leads'
2. Click link '{lead_name}'
3. Read the result (fields)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#16, L2#19.
- Warning: DANGEROUS, not performed: Create Account starts a new record; not part of this read-only task
- Warning: DANGEROUS, not performed: Compose Email could send mail outside the sandbox if submitted
- Warning: DANGEROUS, not performed: Compose opens a mail composer that can send mail outside the sandbox
