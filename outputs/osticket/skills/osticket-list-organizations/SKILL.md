---
name: osticket-list-organizations
description: Use to list organizations in the staff panel. Returns the organization rows (Name, Users, Created, Last Updated). Works on osTicket; returns Organization rows.
---

# Osticket List Organizations

Use to list organizations in the staff panel. Returns the organization rows (Name, Users, Created, Last Updated).

Learned automatically by nightskill from osTicket (run `osticket-12172049-2ded`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `osticket_list_organizations` on the `nightskill-osticket` MCP server
(no arguments).
It returns: Organization rows

## Steps (what the tool does in the app)

1. Open the page `/scp/orgs.php` of the app
2. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#83.
- Warning: DANGEROUS, not performed: Log Out ends the staff session
- Warning: DANGEROUS, not performed: mass delete removes tickets permanently; the task forbids deleting
- Warning: DANGEROUS, not performed: mass delete removes the selected tickets
