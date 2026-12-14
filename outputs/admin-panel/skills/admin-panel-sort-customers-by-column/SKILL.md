---
name: admin-panel-sort-customers-by-column
description: Sort the Customers list by a column (NAME, EMAIL, COMPANY, CITY or STATUS) and return the rows in the new order. Works on Acme CRM (Django admin); returns Customer rows after sorting.
---

# Admin Panel Sort Customers By Column

Sort the Customers list by a column (NAME, EMAIL, COMPANY, CITY or STATUS) and return the rows in the new order.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141901-b5e5`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_sort_customers_by_column` on the `nightskill-admin-panel` MCP server
(`column`: Column header: NAME, EMAIL, COMPANY, CITY or STATUS).
It returns: Customer rows after sorting

## Steps (what the tool does in the app)

1. Click link 'Customers'
2. Click link '{column}'
3. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#891, L2#847.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: bulk delete action combo; never delete customers
- Warning: DANGEROUS, not performed: Go applies the selected bulk action, which may delete customers
