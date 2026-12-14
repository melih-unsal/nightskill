---
name: todo-delete
description: Delete one task by its title using its row delete button. Returns the visible text of the remaining list. Works on Tasks (TodoMVC style web app); returns Visible text of the remaining tasks and the items left counter.
---

# Todo Delete

Delete one task by its title using its row delete button. Returns the visible text of the remaining list.

Learned automatically by nightskill from Tasks (TodoMVC style web app) (run `todo-12141635-e5ff`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `todo_delete` on the `nightskill-todo` MCP server
(`title`: Exact title of the existing task to delete).
It returns: Visible text of the remaining tasks and the items left counter

## Steps (what the tool does in the app)

1. Click link 'All'
2. Click button 'Delete {title}'
3. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#757, L2#735, L2#761.
- Warning: DANGEROUS, not performed: Clear completed removes tasks in bulk; not allowed for this objective
