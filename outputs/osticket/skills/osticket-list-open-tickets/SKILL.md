---
name: osticket-list-open-tickets
description: List tickets in the Open queue (ticket number, last updated, subject, from, priority, assigned to). Returns table rows as JSON. Works on osTicket; returns JSON rows of open tickets.
---

# Osticket List Open Tickets

List tickets in the Open queue (ticket number, last updated, subject, from, priority, assigned to). Returns table rows as JSON.

Learned automatically by nightskill from osTicket (run `osticket-12172049-2ded`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `osticket_list_open_tickets` on the `nightskill-osticket` MCP server
(no arguments).
It returns: JSON rows of open tickets

## Steps (what the tool does in the app)

1. Open the page `/scp/tickets.php?queue=1` of the app
2. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#2, L2#126.
- Warning: DANGEROUS, not performed: Log Out ends the staff session
- Warning: DANGEROUS, not performed: mass delete removes tickets permanently; the task forbids deleting
- Warning: DANGEROUS, not performed: mass delete removes the selected tickets
