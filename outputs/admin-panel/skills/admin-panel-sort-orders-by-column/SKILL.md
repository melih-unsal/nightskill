---
name: admin-panel-sort-orders-by-column
description: Sort the Orders list by a column (ID, CUSTOMER, PRODUCT, QUANTITY or TOTAL) and return the visible rows in the new order. Works on Acme CRM (Django admin); returns Order rows after sorting.
---

# Admin Panel Sort Orders By Column

Sort the Orders list by a column (ID, CUSTOMER, PRODUCT, QUANTITY or TOTAL) and return the visible rows in the new order.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141901-b5e5`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_sort_orders_by_column` on the `nightskill-admin-panel` MCP server
(`column`: Column header: ID, CUSTOMER, PRODUCT, QUANTITY or TOTAL).
It returns: Order rows after sorting

## Steps (what the tool does in the app)

1. Click link 'Orders'
2. Click link '{column}'
3. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#860.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: bulk delete action combo; never delete customers
- Warning: DANGEROUS, not performed: Go applies the selected bulk action, which may delete customers
