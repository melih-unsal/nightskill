---
name: admin-panel-list-orders-by-status
description: List the orders having a given status (New, Paid, Shipped or Cancelled). Works on Acme CRM (Django admin); returns result count text and order rows for the status.
---

# Admin Panel List Orders By Status

List the orders having a given status (New, Paid, Shipped or Cancelled).

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141555-7ab4`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_list_orders_by_status` on the `nightskill-admin-panel` MCP server
(`status`: New, Paid, Shipped or Cancelled).
It returns: result count text and order rows for the status

## Steps (what the tool does in the app)

1. Click link 'Orders'
2. Click link '{status}'
3. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#533, L2#489, L2#496, L2#506.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: The bulk action combobox offers Delete selected customers; never choose it.
- Warning: DANGEROUS, not performed: Change my password would modify the account password
