---
name: todo-add
description: Use to add a new task. Types the title into the 'New task title' textbox and clicks 'Add'. Returns the list of task row names after adding, so the new title can be confirmed. Works on Tasks (TodoMVC style web app); returns Names of the visible task list items (each shown as 'title ×') after the task was added.
---

# Todo Add

Use to add a new task. Types the title into the 'New task title' textbox and clicks 'Add'. Returns the list of task row names after adding, so the new title can be confirmed.

Learned automatically by nightskill from Tasks (TodoMVC style web app) (run `todo-12101507-0b83`, 2026-12-10).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `todo_add` on the `nightskill-todo` MCP server
(`title`: Title of the task to add).
It returns: Names of the visible task list items (each shown as 'title ×') after the task was added.

## Steps (what the tool does in the app)

1. Type `{title}` into textbox 'New task title' (replacing its content)
2. Click button 'Add'
3. Wait 1.0 s
4. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#154, L2#173, L2#170, L2#160, L2#165.
- Warning: DANGEROUS, not performed: Delete all removes every task; must not be pressed
- Warning: DANGEROUS, not performed: Clear completed permanently removes completed tasks
- Warning: DANGEROUS, not performed: Delete all removes every task
