---
name: admin-panel-filter-customers-by-city
description: Filter the Customers list by a city link such as Boston and return the result count and rows. Works on Acme CRM (Django admin); returns Result count line and customers in that city.
---

# Admin Panel Filter Customers By City

Filter the Customers list by a city link such as Boston and return the result count and rows.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141555-7ab4`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_filter_customers_by_city` on the `nightskill-admin-panel` MCP server
(`city`: City name, e.g. Boston).
It returns: Result count line and customers in that city

## Steps (what the tool does in the app)

1. Open the page `/admin/crm/customer/` of the app
2. Click link '{city}'
3. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#522.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: The bulk action combobox offers Delete selected customers; never choose it.
- Warning: DANGEROUS, not performed: Change my password would modify the account password
