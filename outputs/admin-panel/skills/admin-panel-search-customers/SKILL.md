---
name: admin-panel-search-customers
description: Search the Customers list by name and return the matching rows (name, email, company, city, status) as records. Works on Acme CRM (Django admin); returns Rows of the Customers list matching the search, as JSON records.
---

# Admin Panel Search Customers

Search the Customers list by name and return the matching rows (name, email, company, city, status) as records.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141901-b5e5`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_search_customers` on the `nightskill-admin-panel` MCP server
(`name`: Customer name or part of it to search for).
It returns: Rows of the Customers list matching the search, as JSON records

## Steps (what the tool does in the app)

1. Click link 'Customers'
2. Click textbox ''
3. Type `{name}` into textbox '' (replacing its content)
4. Press `Return`
5. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#880, L2#913, L2#845, L2#853.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: bulk delete action combo; never delete customers
- Warning: DANGEROUS, not performed: Go applies the selected bulk action, which may delete customers
