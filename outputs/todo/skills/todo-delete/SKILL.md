---
name: todo-delete
description: Use to permanently delete one existing task by clicking its row delete button 'Delete <title>'. Other tasks remain. Does not touch 'Delete all' or 'Clear completed'. Returns the task rows remaining after deletion. Works on Tasks (TodoMVC style web app); returns Names of the remaining task rows after the deletion.
---

# Todo Delete

Use to permanently delete one existing task by clicking its row delete button 'Delete <title>'. Other tasks remain. Does not touch 'Delete all' or 'Clear completed'. Returns the task rows remaining after deletion.

Learned automatically by nightskill from Tasks (TodoMVC style web app) (run `todo-12101528-4483`, 2026-12-10).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `todo_delete` on the `nightskill-todo` MCP server
(`title`: Title of the existing task to delete).
It returns: Names of the remaining task rows after the deletion.

## Steps (what the tool does in the app)

1. Click button 'Delete {title}'
2. Wait 0.5 s
3. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#174, L2#159, L2#156, L2#170.
- Warning: DANGEROUS, not performed: Delete all removes every task; must not be pressed
- Warning: DANGEROUS, not performed: Clear completed permanently removes completed tasks
- Warning: DANGEROUS, not performed: Delete all removes every task
