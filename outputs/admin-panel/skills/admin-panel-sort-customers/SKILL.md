---
name: admin-panel-sort-customers
description: Sort the customer list by a column header (NAME, EMAIL, COMPANY, CITY or STATUS) and return the reordered rows. Works on Acme CRM (Django admin); returns Customer rows in sorted order.
---

# Admin Panel Sort Customers

Sort the customer list by a column header (NAME, EMAIL, COMPANY, CITY or STATUS) and return the reordered rows.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141555-7ab4`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_sort_customers` on the `nightskill-admin-panel` MCP server
(`column`: NAME, EMAIL, COMPANY, CITY or STATUS).
It returns: Customer rows in sorted order

## Steps (what the tool does in the app)

1. Open the page `/admin/crm/customer/` of the app
2. Click link '{column}'
3. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#464, L2#471.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: The bulk action combobox offers Delete selected customers; never choose it.
- Warning: DANGEROUS, not performed: Change my password would modify the account password
