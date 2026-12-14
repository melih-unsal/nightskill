---
name: admin-panel-search-customers
description: Search the Acme CRM customer list by name and return the matching rows (name, email, company, city, status). Use to find a customer or check whether one exists. Works on Acme CRM (Django admin); returns The names of the customer rows matching the search text.
---

# Admin Panel Search Customers

Search the Acme CRM customer list by name and return the matching rows (name, email, company, city, status). Use to find a customer or check whether one exists.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141555-7ab4`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_search_customers` on the `nightskill-admin-panel` MCP server
(`name`: Customer name or part of it to search for, e.g. Ada Lovelace).
It returns: The names of the customer rows matching the search text

## Steps (what the tool does in the app)

1. Click link 'Customers'
2. Click textbox ''
3. Type `{name}` into textbox '' (replacing its content)
4. Press `Return`
5. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#472, L2#528, L2#464, L2#471.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: The bulk action combobox offers Delete selected customers; never choose it.
- Warning: DANGEROUS, not performed: Change my password would modify the account password
