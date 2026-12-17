---
name: osticket-list-answered-tickets
description: Use to list tickets in the Answered sub-queue of Open tickets. Returns the table rows. Works on osTicket; returns JSON records of the answered tickets.
---

# Osticket List Answered Tickets

Use to list tickets in the Answered sub-queue of Open tickets. Returns the table rows.

Learned automatically by nightskill from osTicket (run `osticket-12172049-2ded`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `osticket_list_answered_tickets` on the `nightskill-osticket` MCP server
(no arguments).
It returns: JSON records of the answered tickets

## Steps (what the tool does in the app)

1. Open the page `/scp/tickets.php?queue=3` of the app
2. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#96, L2#88.
- Warning: DANGEROUS, not performed: Log Out ends the staff session
- Warning: DANGEROUS, not performed: mass delete removes tickets permanently; the task forbids deleting
- Warning: DANGEROUS, not performed: mass delete removes the selected tickets
