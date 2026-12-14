---
name: admin-panel-list-orders-by-status
description: List the orders with a given status (New, Paid, Shipped or Cancelled) and the result count. Works on Acme CRM (Django admin); returns Visible text of the filtered Orders list with 'N results (8 total)'.
---

# Admin Panel List Orders By Status

List the orders with a given status (New, Paid, Shipped or Cancelled) and the result count.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141901-b5e5`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_list_orders_by_status` on the `nightskill-admin-panel` MCP server
(`status`: New, Paid, Shipped or Cancelled).
It returns: Visible text of the filtered Orders list with 'N results (8 total)'

## Steps (what the tool does in the app)

1. Click link 'Orders'
2. Click link '{status}'
3. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#873, L2#859, L2#905.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: bulk delete action combo; never delete customers
- Warning: DANGEROUS, not performed: Go applies the selected bulk action, which may delete customers
