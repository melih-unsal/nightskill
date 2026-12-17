---
name: osticket-search-tickets
description: Use to search tickets by a keyword query from the staff panel. Returns the matching ticket rows. Works on osTicket; returns Ticket rows matching the query.
---

# Osticket Search Tickets

Use to search tickets by a keyword query from the staff panel. Returns the matching ticket rows.

Learned automatically by nightskill from osTicket (run `osticket-12172049-2ded`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `osticket_search_tickets` on the `nightskill-osticket` MCP server
(`query`: Search text).
It returns: Ticket rows matching the query

## Steps (what the tool does in the app)

1. Open the page `/scp/tickets.php?queue=1` of the app
2. Click textbox 'query'
3. Type `{query}` into textbox 'query' (replacing its content)
4. Press `Return`
5. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#4, L2#15.
- Warning: DANGEROUS, not performed: Log Out ends the staff session
- Warning: DANGEROUS, not performed: mass delete removes tickets permanently; the task forbids deleting
- Warning: DANGEROUS, not performed: mass delete removes the selected tickets
