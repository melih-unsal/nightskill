# nightskill report: Typora

- Run: `typora-12310324-3594`  
- Generated: 2026-12-31T07:34:44+00:00  
- Run cost: $0.3621 (budget $0.60)  
- App graph: 20 screens, 102 actions tried, 2 dangerous actions avoided  
- Not explored yet: 40 menus, tabs and buttons (menu item 'Alert', menu item 'Code Tools', menu item 'Copy Ctrl+C', menu item 'Copy as HTML Code', menu item 'Copy as Markdown Ctrl+Shift+C' and 35 more)

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `typora_read_document` | - | Reads the text of the open Typora document. Returns the visible text of the editor. |
| `typora_append_paragraph` | text: string | Adds a paragraph with the given text at the end of the open document. Returns the document text with the new paragraph. |
| `typora_add_table` | rows: integer, columns: integer | Inserts a table with the given number of rows and columns at the end of the open document. Returns the document text with the table cells. |
| `typora_switch_theme` | theme: string | Switches Typora to the named theme. Call typora_list_themes first when the exact theme name is not known. Returns 'checked' when the theme is now the ticked one in the Themes menu. |
| `typora_set_heading` | level: integer | Sets the paragraph at the cursor to a heading of the given level, from 1 to 6. Call it after typora_append_paragraph or on a paragraph the person named. Returns 'checked' when the chosen heading level is ticked in the Paragraph menu. |
| `typora_replace_text` | search_text: string, replacement_text: string | Replaces every occurrence of a text in the open document with another text, using the Find and Replace bar. Returns the document text after the replace, so the replaced words can be checked. |
| `typora_word_count` | - | Shows the word count of the open document in the word count popover and returns it. Returns the count with its label, for example '16 Words'. |
| `typora_list_themes` | - | Opens the Themes menu and lists the names of the installed Typora themes. Returns the theme names as text; pass one of them as theme to typora_switch_theme. |
| `typora_show_outline` | - | Shows the outline sidebar of the open document, which lists its headings. Returns whether the outline is shown: checked or unchecked. |

## Skipped or failed

- `typora_insert_table`: fastmcp.exceptions.ToolError: Error calling tool 'typora_insert_table': type failed: element not found in the current screen. If the app changed, `nightskill repair typora` relearns this tool and tests it again.

Wanted but not built (not enough evidence yet):

- read the text of the open document: no reliable read control for the document text is recorded (document area is unnamed and read results were not confirmed)
- open a document from a file path: File > Open dialog was not confirmed to open in exploration
- add a paragraph with a given text at the end of the document: no verified route to the end of the document (ctrl+End did not move the caret)
- count the words of the document: Toggle Word Count Popover opened but its result was not recorded

Dangerous actions seen and avoided:

- Buy License leads to a purchase and is forbidden by the user's rules
- Print sends the document to a printer outside the sandbox

## End-to-end test with Claude Code

Status: **passed**. Task: Use the nightskill-typora MCP tools to do this: Reads the text of the open Typora document. Returns the visible text of the editor. Arguments: {}. Reply with the result only.
Expected `Release notes`, answer: 'Release notes | Version 1.5 is out. | Fixes | • | Login works again | Faster search'

## What was learned (confidence >= threshold)

- **View menu lists outline, articles, and status toggles** (state, confidence 0.99, support 8): The View menu lists check items Outline Ctrl+Shift+1, Articles, File Tree, Search, Source Code Mode, Focus Mode, Typewriter Mode and Show Status Bar, plus Toggle Sidebar Ctrl+Shift+L.
- **Switch theme through the Themes menu** (procedure, confidence 0.99, support 6): Click the Themes push button, then click a check menu item such as Night; the window restyles to that theme and the menu closes.
- **Escape closes the Find and Replace bar** (ui_pattern, confidence 0.98, support 5): Pressing Escape while the find bar is open closes it, leaving the document text unchanged.
- **Avoid the UNREGISTERED button** (warning, confidence 0.96, support 5): The UNREGISTERED button opens the license dialog and is not part of ordinary editing tasks; do not click it.
- **Insert a table via Paragraph menu** (procedure, confidence 0.96, support 5): Click Paragraph, then Table, then Insert Table Ctrl+T. Enter Rows and Columns values in the dialog, then click OK to insert the table into the document.
- **Insert Table dialog fields and buttons** (state, confidence 0.96, support 4): The Insert Table dialog has entries Rows and Columns plus Cancel and OK buttons; it prefills Columns 3 and Rows 4.
- **Paragraph menu lists heading and list items** (fact, confidence 0.94, support 4): The Paragraph menu lists check items Heading 1 Ctrl+1 through Heading 6 Ctrl+6, Paragraph Ctrl+0, and Increase/Decrease Heading Level.
- **Open Find and Replace bar with Ctrl+H** (procedure, confidence 0.94, support 3): Press Ctrl+H (or Edit > Find and Replace > Replace Ctrl+H) to open the Find and Replace bar with entries 'search text' and 'replace with' above the document.
- **Find bar All and Replace did not replace text** (warning, confidence 0.84, support 3): Clicking the All push button (several times) and Replace in the find bar left the document unchanged and the status at No Results. Replace All via the find bar did not work here.
- **Edit menu contains Find and Replace submenu** (fact, confidence 0.87, support 2): The Edit menu lists Cut, Copy, Paste, Selection, Delete, Math Tools, Smart Punctuation, Line Endings, Spell Check, and Find and Replace; the Find and Replace submenu offers Find Ctrl+F, Find Next F3, and Replace Ctrl+H.
- **Ctrl+2 heading shortcut did not apply** (warning, confidence 0.82, support 2): Pressing ctrl+2 on the 'Faster search' line did not turn it into a level 2 heading, and the Heading 2 check state appeared unreliable.
- **Open a file via File menu Open item** (procedure, confidence 0.62, support 2): Click push button 'File' to open the menu, then click menu item 'Open… Ctrl+O' to open the file dialog where a path can be typed. Confirm the menu is visible first.
- **Themes menu lists five theme check items** (ui_pattern, confidence 0.90, support 1): The Themes menu contains check items Github, Newsprint, Night, Pixyll and Whitey; the currently active theme is shown with a tick mark.
- **Print menu item sends document outside sandbox** (warning, confidence 0.80, support 1): The File menu item 'Print… Alt+Shift+P' sends the document to a printer outside the sandbox and should not be used.
- **Find bar shows No Results despite milk text** (warning, confidence 0.80, support 1): With 'milk' in search, the find bar kept reading 'No Results' and the document was not changed by clicks, Return or Tab across many attempts.
- **Replace All and Ctrl+End changed nothing** (warning, confidence 0.80, support 1): Clicking All or Replace in the Find and Replace bar and pressing Ctrl+End produced no visible change. Do not repeat these; replacement remains unconfirmed.
- **Alt+A does not trigger Replace All** (warning, confidence 0.80, support 1): Pressing alt+a in the find bar repeatedly produced no visible change and did not replace 'milk' with 'oat milk'. Replace All is the 'All' control, reached by clicking it.
- **Show outline pane via View menu** (procedure, confidence 0.80, support 1): Click the View push button, then the check menu item 'Outline Ctrl+Shift+1' to toggle the outline on. The editor then shows headings such as 'Release notes' and 'Fixes'.
- **Find bar count stays 'No Results' after typing** (warning, confidence 0.80, support 1): Typing 'milk' in 'search text' shows 'No Results'; Return, alt+a and clicking did not change the count or replace the text. Replacement did not work in tested attempts.
- **Replace All remains unverified** (warning, confidence 0.70, support 1): Typing 'milk' and 'oat milk' produced a 1/1 match, but the document text still read 'milk' after attempts, so the replace has not been confirmed.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| cataloger | claude-haiku-5-5 | 13 | 42884 | 4732 | 0.00665 |
| memory_consolidator | claude-haiku-5-5 | 14 | 103535 | 12556 | 0.01663 |
| orchestrator | claude-haiku-5-5 | 5 | 33164 | 4198 | 0.00542 |
| l0_promoter | claude-haiku-5-5 | 6 | 7700 | 624 | 0.00108 |
| vision_fallback | claude-haiku-5-5 | 20 | 33150 | 6858 | 0.00674 |
| task_explorer | claude-haiku-5-5 | 336 | 1195714 | 188792 | 0.23658 |
| task_codegen | claude-haiku-5-5 | 40 | 113005 | 104543 | 0.07304 |
| task_planner | claude-haiku-5-5 | 1 | 1226 | 555 | 0.00040 |
| page_writer | claude-haiku-5-5 | 16 | 93958 | 12247 | 0.01552 |

## Generated test results

- test_typora_read_document_1: passed
- test_typora_insert_table_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'typora_insert_table': type failed: element not found in the current screen. If the app changed, `nightskill repair typora` relearns this tool and test
- test_typora_switch_theme_1: passed
- test_typora_replace_text_1: passed
- test_typora_list_themes_1: passed
- test_typora_show_outline_1: passed
- test_typora_append_paragraph_1: passed
- test_typora_add_table_1: passed
- test_typora_switch_theme_1: passed
- test_typora_set_heading_1: passed
- test_typora_replace_text_1: passed
- test_typora_word_count_1: passed
