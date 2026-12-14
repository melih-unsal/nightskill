---
name: admin-panel-change-order-status
description: Change an order's status and save; returns the confirmation message. Works on Acme CRM (Django admin); returns page text including 'was changed successfully'.
---

# Admin Panel Change Order Status

Change an order's status and save; returns the confirmation message.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141555-7ab4`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_change_order_status` on the `nightskill-admin-panel` MCP server
(`order_id`: Order ID number as shown in the Orders list; `new_status`: New, Paid, Shipped or Cancelled).
It returns: page text including 'was changed successfully'

## Steps (what the tool does in the app)

1. Click link 'Orders'
2. Click link '{order_id}'
3. Choose `{new_status}` in combobox 'Status:'
4. Click button '_save'
5. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#534, L2#526, L2#503, L2#488.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: The bulk action combobox offers Delete selected customers; never choose it.
- Warning: DANGEROUS, not performed: Change my password would modify the account password
