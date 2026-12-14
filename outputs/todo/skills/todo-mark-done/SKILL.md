---
name: todo-mark-done
description: Mark an existing task as done by its title. Returns the visible text afterwards, including the updated items left counter. Works on Tasks (TodoMVC style web app); returns Visible text of the task list with the updated items left counter.
---

# Todo Mark Done

Mark an existing task as done by its title. Returns the visible text afterwards, including the updated items left counter.

Learned automatically by nightskill from Tasks (TodoMVC style web app) (run `todo-12141635-e5ff`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `todo_mark_done` on the `nightskill-todo` MCP server
(`title`: Exact title of the existing task to mark as done).
It returns: Visible text of the task list with the updated items left counter

## Steps (what the tool does in the app)

1. Click link 'All'
2. Click checkbox 'Mark {title} as done'
3. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#734, L2#758.
- Warning: DANGEROUS, not performed: Clear completed removes tasks in bulk; not allowed for this objective
