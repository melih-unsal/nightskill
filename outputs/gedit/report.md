# nightskill report: gedit

- Run: `gedit-12142241-9585`  
- Generated: 2026-12-14T22:46:39+00:00  
- Run cost: $0.1125 (budget $0.45)  
- App graph: 12 screens, 62 actions tried, 1 dangerous actions avoided  
- Not explored yet: 0 menus, tabs and buttons

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `gedit_write_text` | text: string | Write text into the current gedit document (replaces existing content) and return the document text. |
| `gedit_find_replace_all` | find: string, replace: string | Replace all occurrences of a search text with a replacement text in the current document and return the resulting document text. |
| `gedit_find_replace_count` | find: string, replace: string | Find and replace all occurrences and return the status message showing how many were replaced (or that the text was not found). |

## Skipped or failed

- `gedit_read_document`: AssertionError: inconclusive: the tool read 'hello world', the same as before it acted, so the test cannot tell whether it did anything. Use args or a setup that make its effect show (the square root of 9, not of 0)
assert ('hello world' is None or 'hello world' != 'hello world')
 +  where 'hello world' = <built-in method strip of str object at 0x7efee959ce30>()
 +    where <built-in method strip of str object at 0x7efee959ce30> = 'hello world'.strip
[+4 more lines; full report in element text]
- `gedit_save_as`: AssertionError: got 'Save As'
assert False
 +  where False = check('Save As', 'test_note', None)
 +    where 'Save As' = str('Save As')
- `gedit_get_window_title`: AssertionError: inconclusive: the tool read '*Untitled Document 1 - gedit', the same as before it acted, so the test cannot tell whether it did anything. Use args or a setup that make its effect show (the square root of 9, not of 0)
assert ('*Untitled Document 1 - gedit' is None or '*Untitled Document 1 - gedit' != '*Untitled Document 1 - gedit')
 +  where '*Untitled Document 1 - gedit' = <built-in method strip of str object at 0x7efee95a9700>()
[+5 more lines; full report in element text]
- `gedit_open_menu_commands`: AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Find and Replace', None)
 +    where '[]' = str('[]')
- `gedit_find_replace_options`: AssertionError: got 'Untitled Document 1 | Replace with | Find'
assert False
 +  where False = check('Untitled Document 1 | Replace with | Find', 'Match case', None)
 +    where 'Untitled Document 1 | Replace with | Find' = str('Untitled Document 1 | Replace with | Find')
- `gedit_open_files_dialog_list`: no test case
- `gedit_save_as_dialog_list`: no test case

Dangerous actions seen and avoided:

- Close would exit the editor window and end the session

## End-to-end test with Claude Code

Status: **passed**. Task: Use the nightskill-gedit MCP tools to do this: Write text into the current gedit document (replaces existing content) and return the document text. Arguments: {"text": "hello world"}. Reply with the result only.
Expected `hello world`, answer: 'hello world'

## What was learned (confidence >= threshold)

- **Main menu lists document and view commands** (fact, confidence 0.95, support 1): The Menu toggle opens a popover listing Reload, Print, Fullscreen, New Window, Save As, Save All, Find, Find and Replace, Go to Line, View, Tools, Preferences, Keyboard Shortcuts, Help, About gedit.
- **Find and Replace dialog controls** (state, confidence 0.90, support 1): Find and Replace offers combo boxes 'Find' and 'Replace with', check boxes for wrap around, backwards, regex, whole word and match case, and push buttons 'Replace All' and 'Find'.
- **New untitled document shows unsaved marker** (fact, confidence 0.90, support 1): A new gedit document is titled 'Untitled Document 1'; after typing, the title and window gain an asterisk indicating unsaved changes.
- **Save As Name field keeps previous text** (warning, confidence 0.90, support 1): The Name field in Save As retains the default name and typing appends to it; Ctrl+A did not clear it, producing mangled filenames like 'Untitled Document 1test_note.txttest_note.txt'.
- **Close button on untitled gedit window ends session** (warning, confidence 0.90, support 1): Clicking push button 'Close' on the untitled gedit window would exit the editor and end the session. Avoid it unless intended.
- **Save As dialog layout and navigation** (state, confidence 0.85, support 1): Save As shows a Name field, a Create Folder toggle, sidebar entries Home, Desktop and Other Locations, and an Up Path button that moves the path bar up to tmp, var and File System Root.
- **Escape and Cancel dismiss dialogs without side effects** (ui_pattern, confidence 0.80, support 1): Escape and the Cancel push button close Save As and Find and Replace back to the document window, leaving the buffer unchanged; Escape also cancels the Folder Name prompt.
- **Saved file appears in Documents as Text** (fact, confidence 0.80, support 1): After saving, the Open Files dialog lists the document in ~/Documents with size 12 bytes and type Text.
- **Save a gedit document to a named file in a folder** (procedure, confidence 0.80, support 1): Press Ctrl+S to open Save As, double-click table cell 'Documents' to enter the folder, clear the Name field fully, type the filename, then click Save.
- **Replace All can produce unexpected text** (warning, confidence 0.80, support 1): Replace All on 'world' with 'hi' changed 'hello hello world' to 'worldhi worldhi world' because the Find field had appended text; verify field contents before replacing.
- **Create Folder opens an unneeded Folder Name prompt** (warning, confidence 0.75, support 1): Clicking Create Folder in Save As opens a 'Folder Name' entry with focus, which does not help save the file; Escape cancels it back to Save As.
- **Save an untitled document via Save As dialog** (procedure, confidence 0.70, support 1): Press ctrl+shift+s to open Save As, navigate with the Up Path and toggle buttons to a folder, and enter a name in the Name field; Cancel or Escape returns to the document without saving.
- **Replace All reports when text is not found** (fact, confidence 0.70, support 1): Clicking Replace All with 'hello' not present in the document shows the message '“hello” not found'.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| codegen | claude-sonnet-5-5 | 5 | 19445 | 4787 | 0.09319 |
| explorer | claude-haiku-5-5 | 27 | 79410 | 10581 | 0.01418 |
| memory_consolidator | claude-haiku-5-5 | 3 | 19345 | 3001 | 0.00343 |
| orchestrator | claude-haiku-5-5 | 3 | 9803 | 1398 | 0.00168 |

## Generated test results

- test_gedit_write_text_1: passed
- test_gedit_read_document_1: FAILED AssertionError: inconclusive: the tool read 'hello world', the same as before it acted, so the test cannot tell whether it did anything. Use args or a setup that make its effect show (the square root 
- test_gedit_find_replace_all_1: passed
- test_gedit_save_as_1: FAILED AssertionError: got 'Save As'
assert False
 +  where False = check('Save As', 'test_note', None)
 +    where 'Save As' = str('Save As')
- test_gedit_get_window_title_1: FAILED AssertionError: inconclusive: the tool read '*Untitled Document 1 - gedit', the same as before it acted, so the test cannot tell whether it did anything. Use args or a setup that make its effect show 
- test_gedit_open_menu_commands_1: FAILED AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Find and Replace', None)
 +    where '[]' = str('[]')
- test_gedit_find_replace_options_1: FAILED AssertionError: got 'Untitled Document 1 | Replace with | Find'
assert False
 +  where False = check('Untitled Document 1 | Replace with | Find', 'Match case', None)
 +    where 'Untitled Document 1 |
- test_gedit_find_replace_count_1: passed
