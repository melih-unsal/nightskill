---
name: todo-add
description: Add a new task to the todo list by its title. Returns the visible text of the list after adding, including the new task and the items counter. Works on Tasks (TodoMVC style web app); returns Visible text of the task list, containing the new task title and the items left counter.
---

# Todo Add

Add a new task to the todo list by its title. Returns the visible text of the list after adding, including the new task and the items counter.

Learned automatically by nightskill from Tasks (TodoMVC style web app) (run `todo-12141635-e5ff`, 2026-12-14).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `todo_add` on the `nightskill-todo` MCP server
(`title`: Title of the task to add).
It returns: Visible text of the task list, containing the new task title and the items left counter

## Steps (what the tool does in the app)

1. Click link 'All'
2. Type `{title}` into textbox 'New task title' (replacing its content)
3. Press `Return`
4. Read the result (texts)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#756, L2#732, L2#760, L2#733.
- Warning: DANGEROUS, not performed: Clear completed removes tasks in bulk; not allowed for this objective
