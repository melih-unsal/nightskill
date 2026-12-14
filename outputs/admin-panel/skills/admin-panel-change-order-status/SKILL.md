---
name: admin-panel-change-order-status
description: Change an order's status and save; returns the confirmation message. Works on Acme CRM (Django admin); returns Page JSON containing the 'was changed successfully' message.
---

# Admin Panel Change Order Status

Change an order's status and save; returns the confirmation message.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141901-b5e5`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_change_order_status` on the `nightskill-admin-panel` MCP server
(`order_id`: Order ID as shown in the Orders list, e.g. 8; `new_status`: New, Paid, Shipped or Cancelled).
It returns: Page JSON containing the 'was changed successfully' message

## Steps (what the tool does in the app)

1. Click link 'Orders'
2. Click link '{order_id}'
3. Choose `{new_status}` in combobox 'Status:'
4. Click button '_save'
5. Read the result (page)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#875, L2#914, L2#858.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: bulk delete action combo; never delete customers
- Warning: DANGEROUS, not performed: Go applies the selected bulk action, which may delete customers
