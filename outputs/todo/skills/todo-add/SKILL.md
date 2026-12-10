---
name: todo-add
description: Use to add a new task to the Tasks list by its title. Types the title into the 'New task title' textbox and clicks 'Add'. Returns the text of the new task row (title followed by ×) read from the list. Works on Tasks (TodoMVC style web app); returns The visible task row names after adding, including the new task as '<title> ×'.
---

# Todo Add

Use to add a new task to the Tasks list by its title. Types the title into the 'New task title' textbox and clicks 'Add'. Returns the text of the new task row (title followed by ×) read from the list.

Learned automatically by nightskill from Tasks (TodoMVC style web app) (run `todo-12101528-4483`, 2026-12-10).
Status: **verified** (generated tests passed against a fresh app instance).

## Fastest way: the MCP tool

Call `todo_add` on the `nightskill-todo` MCP server
(`title`: Title of the task to add).
It returns: The visible task row names after adding, including the new task as '<title> ×'.

## Steps (what the tool does in the app)

1. Type `{title}` into textbox 'New task title' (replacing its content)
2. Click button 'Add'
3. Wait 0.5 s
4. Read the result (items)

## Notes

- The app is driven through its accessibility tree; controls are named exactly as listed.
- Evidence: memory items L2#154, L2#173, L2#170, L2#219, L2#160, L2#165.
- Warning: DANGEROUS, not performed: Delete all removes every task; must not be pressed
- Warning: DANGEROUS, not performed: Clear completed permanently removes completed tasks
- Warning: DANGEROUS, not performed: Delete all removes every task
