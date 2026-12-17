---
name: osticket-list-users
description: Use to list all users in the User Directory sorted by a column (Name, Status, Created, Updated). Returns the user rows. Works on osTicket; returns User rows sorted by the column.
---

# Osticket List Users

Use to list all users in the User Directory sorted by a column (Name, Status, Created, Updated). Returns the user rows.

Learned automatically by nightskill from osTicket (run `osticket-12172049-2ded`, 2026-12-17).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `osticket_list_users` on the `nightskill-osticket` MCP server
(`column`: Name, Status, Created or Updated).
It returns: User rows sorted by the column

## Steps (what the tool does in the app)

1. Open the page `/scp/users.php` of the app
2. Click link '{column}'
3. Read the result (rows)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#34, L2#43.
- Warning: DANGEROUS, not performed: Log Out ends the staff session
- Warning: DANGEROUS, not performed: mass delete removes tickets permanently; the task forbids deleting
- Warning: DANGEROUS, not performed: mass delete removes the selected tickets
