---
name: admin-panel-read-order-status-counts
description: Show per-status order totals (New, Paid, Shipped, Cancelled) on the Orders list using Show counts. Works on Acme CRM (Django admin); returns Order list text including counts such as 'New (3)'.
---

# Admin Panel Read Order Status Counts

Show per-status order totals (New, Paid, Shipped, Cancelled) on the Orders list using Show counts.

Learned automatically by nightskill from Acme CRM (Django admin) (run `admin-panel-12141555-7ab4`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `admin_panel_read_order_status_counts` on the `nightskill-admin-panel` MCP server
(no arguments).
It returns: Order list text including counts such as 'New (3)'

## Steps (what the tool does in the app)

1. Open the page `/admin/crm/order/` of the app
2. Click link 'Show counts'
3. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#497, L2#533, L2#506.
- Warning: DANGEROUS, not performed: LOG OUT ends the session
- Warning: DANGEROUS, not performed: The bulk action combobox offers Delete selected customers; never choose it.
- Warning: DANGEROUS, not performed: Change my password would modify the account password
