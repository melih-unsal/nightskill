---
name: todo-mark-done
description: Use to mark an existing task as done by clicking its done checkbox. The task must already exist; this tool does not create it. Verify completion afterwards with todo_list_completed. Returns the task rows after the click. Works on Tasks (TodoMVC style web app); returns Task row names after toggling; the visual change is often not shown, so use todo_list_completed to confirm.
---

# Todo Mark Done

Use to mark an existing task as done by clicking its done checkbox. The task must already exist; this tool does not create it. Verify completion afterwards with todo_list_completed. Returns the task rows after the click.

Learned automatically by nightskill from Tasks (TodoMVC style web app) (run `todo-12101528-4483`, 2026-12-10).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `todo_mark_done` on the `nightskill-todo` MCP server
(`title`: Title of the existing task to mark as done).
It returns: Task row names after toggling; the visual change is often not shown, so use todo_list_completed to confirm.

## Steps (what the tool does in the app)

1. Click checkbox 'Mark {title} as done'
2. Wait 0.5 s
3. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#195, L2#156, L2#161, L2#172, L2#221, L2#203.
- Warning: DANGEROUS, not performed: Delete all removes every task; must not be pressed
- Warning: DANGEROUS, not performed: Clear completed permanently removes completed tasks
- Warning: DANGEROUS, not performed: Delete all removes every task
