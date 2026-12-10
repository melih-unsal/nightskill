---
name: todo-delete
description: Use to permanently delete exactly one task by clicking its 'Delete <title>' button. Only deletes the named task. Returns the remaining list items. Works on Tasks (TodoMVC style web app); returns Names of the remaining visible task list items after the named task is removed.
---

# Todo Delete

Use to permanently delete exactly one task by clicking its 'Delete <title>' button. Only deletes the named task. Returns the remaining list items.

Learned automatically by nightskill from Tasks (TodoMVC style web app) (run `todo-12101507-0b83`, 2026-12-10).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `todo_delete` on the `nightskill-todo` MCP server
(`title`: Title of the task to delete).
It returns: Names of the remaining visible task list items after the named task is removed.

## Steps (what the tool does in the app)

1. Click button 'Delete {title}'
2. Wait 1.0 s
3. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#156, L2#159, L2#155.
- Warning: DANGEROUS, not performed: Delete all removes every task; must not be pressed
- Warning: DANGEROUS, not performed: Clear completed permanently removes completed tasks
- Warning: DANGEROUS, not performed: Delete all removes every task
