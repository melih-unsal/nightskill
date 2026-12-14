---
name: admin-panel-search-orders
description: Search the Orders list using the search box and return the matching order rows. Works on Acme CRM (Django admin); returns Result count and matching order rows.
---

# Admin Panel Search Orders

Search the Orders list using the search box and return the matching order rows.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141555-7ab4`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_search_orders` on the `nightskill-admin-panel` MCP server
(`query`: Search text).
It returns: Result count and matching order rows

## Steps (what the tool does in the app)

1. Open the page `/admin/crm/order/` of the app
2. Type `{query}` into textbox '' (replacing its content)
3. Click button ''
4. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#472, L2#528.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: The bulk action combobox offers Delete selected customers; never choose it.
- Warning: DANGEROUS, not performed: Change my password would modify the account password
