---
name: admin-panel-filter-customers-by-status
description: List the customers having a given status (Lead, Active, Churned) using the By status filter on the Customers list. Returns the result count and matching rows. Works on Acme CRM (Django admin); returns Result count line and matching customer rows.
---

# Admin Panel Filter Customers By Status

List the customers having a given status (Lead, Active, Churned) using the By status filter on the Customers list. Returns the result count and matching rows.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141555-7ab4`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_filter_customers_by_status` on the `nightskill-admin-panel` MCP server
(`status`: Lead, Active or Churned).
It returns: Result count line and matching customer rows

## Steps (what the tool does in the app)

1. Open the page `/admin/crm/customer/` of the app
2. Click button 'By status'
3. Click link '{status}'
4. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#464, L2#522, L2#471.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: The bulk action combobox offers Delete selected customers; never choose it.
- Warning: DANGEROUS, not performed: Change my password would modify the account password
