---
name: todo-mark-done
description: Use to mark an existing task as done by clicking its 'Mark <title> as done' checkbox. Returns the list items afterwards; completion is hard to verify visually, so re-check with the Completed filter if needed. Works on Tasks (TodoMVC style web app); returns Names of the visible task list items after toggling the done checkbox.
---

# Todo Mark Done

Use to mark an existing task as done by clicking its 'Mark <title> as done' checkbox. Returns the list items afterwards; completion is hard to verify visually, so re-check with the Completed filter if needed.

Learned automatically by nightskill from Tasks (TodoMVC style web app) (run `todo-12101507-0b83`, 2026-12-10).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `todo_mark_done` on the `nightskill-todo` MCP server
(`title`: Title of the task to mark as done).
It returns: Names of the visible task list items after toggling the done checkbox.

## Steps (what the tool does in the app)

1. Click checkbox 'Mark {title} as done'
2. Wait 1.0 s
3. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#156, L2#172, L2#161.
- Warning: DANGEROUS, not performed: Delete all removes every task; must not be pressed
- Warning: DANGEROUS, not performed: Clear completed permanently removes completed tasks
- Warning: DANGEROUS, not performed: Delete all removes every task
