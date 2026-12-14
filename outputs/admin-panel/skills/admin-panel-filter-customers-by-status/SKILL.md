---
name: admin-panel-filter-customers-by-status
description: List customers having a given status (Lead, Active or Churned) using the sidebar filter; returns the rows. Works on Acme CRM (Django admin); returns Customer rows (name, email, company, city, status) with the given status.
---

# Admin Panel Filter Customers By Status

List customers having a given status (Lead, Active or Churned) using the sidebar filter; returns the rows.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141901-b5e5`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_filter_customers_by_status` on the `nightskill-admin-panel` MCP server
(`status`: Lead, Active or Churned).
It returns: Customer rows (name, email, company, city, status) with the given status

## Steps (what the tool does in the app)

1. Click link 'Customers'
2. Click link '{status}'
3. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#861, L2#847, L2#852.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: bulk delete action combo; never delete customers
- Warning: DANGEROUS, not performed: Go applies the selected bulk action, which may delete customers
