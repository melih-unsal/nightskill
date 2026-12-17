# nightskill report: LibreOffice Writer

- Run: `libreoffice--12172204-738b`  
- Generated: 2026-12-17T22:13:53+00:00  
- Run cost: $0.4857 (budget $5.00)  
- App graph: 511 screens, 1589 actions tried, 5 dangerous actions avoided  
- Not explored yet: 22 menus, tabs and buttons (menu item 'Date (variable)', menu item 'First Author', menu item 'Page Count', menu item 'Subject', menu item 'Time (fix)' and 17 more)

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `libreoffice_writer_write_text` | text: string | Write text into the Writer document body, replacing any existing content. Returns the document text. |
| `libreoffice_writer_count_words` | - | Count the words in the document using the Word Count dialog status; returns the status bar text with word and character counts. |
| `libreoffice_writer_find_text` | find_text: string | Search the document for a word or phrase: opens Find and Replace, enters the search text and selects all matches. Returns the status bar text showing the selection count. |
| `libreoffice_writer_save_document` | file_name: string | Save the document under a file name via the Save As dialog in ODF Text Document (.odt) format. Returns the window title after saving. |
| `libreoffice_writer_extend_selection_left` | - | Select the last character of the document text by pressing shift+Left at the end of the text; returns the status bar text with the selection count. |
| `libreoffice_writer_insert_page_break` | - | Insert a page break at the end of the document text so new content starts on a new page. Returns the status bar text showing the page count (e.g. 'Pages 1 and 2 of 2'). |
| `libreoffice_writer_insert_endnote` | - | Inserts an endnote at the cursor of the document. Returns the visible text. |
| `libreoffice_writer_open_word_count_dialog` | - | Open Tools > Word Count and read the dialog's figures for words and characters, then close it. Returns the visible dialog text. |
| `libreoffice_writer_make_text_bold` | - | Make all text in the document bold. Returns the status bar text showing the selection size. |
| `libreoffice_writer_set_line_spacing_1_15` | - | Set the line spacing of all document text to 1.15 lines. Returns the status bar text of the document. |
| `libreoffice_writer_copy_selection` | - | Select all document text and copy it to the clipboard. Returns the status bar text with the selection count. |
| `libreoffice_writer_undo` | - | Revert the most recent edit of the Writer document with ctrl+z. Returns the document text after the undo. |
| `libreoffice_writer_find_replace` | find: string, replace: string | Replace every occurrence of a word or phrase in the Writer document with another text using Find and Replace. Returns the resulting document text. |
| `libreoffice_writer_find_all` | find_text: string | Select every occurrence of a search text in the Writer document with Find and Replace. Returns the status bar text showing the selection, such as 'Selected: 2 words, 10 characters'. |
| `libreoffice_writer_insert_comment` | - | Insert a comment at the cursor position of the Writer document. Returns the visible text of the window. |
| `libreoffice_writer_new_text_document` | - | Create a new blank Writer text document via File > New > Text Document. Returns the window title of the new document. |
| `libreoffice_writer_open_autotext` | - | Open the AutoText dialog listing stored AutoText entries, return the visible entries and close the dialog. |
| `libreoffice_writer_save_as` | file_name: string | Save the current Writer document under a file name via the Save dialog (File > Save As). Returns the document window title, which then contains the new file name. |
| `libreoffice_writer_insert_footnote` | - | Insert a footnote at the cursor position of the document. Returns the visible text, whose status bar shows the footnote added. |
| `libreoffice_writer_insert_bookmark` | name: string | Insert a named bookmark at the cursor position of the Writer document. Returns the visible text of the Bookmark dialog area after inserting. |
| `libreoffice_writer_apply_font_color` | - | Apply the current font color to all text in the Writer document. Returns the status bar text showing the selection size. |
| `libreoffice_writer_highlight_text` | - | Highlight all text in the Writer document with the current highlighting color. Returns the status bar text showing the selection size. |
| `libreoffice_writer_open_business_cards` | - | Open the Business Cards dialog from File > New > Business Cards, read its visible text, then close it with Cancel. |
| `libreoffice_writer_spelling_check` | - | Open the Spelling dialog for the document text, read what it shows, then close it. Returns the visible text. |
| `libreoffice_writer_find_next` | find_text: string | Find the next occurrence of a search text in the Writer document and select it. Returns the status bar text, which shows 'Selected: ...' when a match was found. |
| `libreoffice_writer_cut_found_text` | find_text: string | Find a word or phrase in the Writer document and cut every match out of it; returns the remaining document text. |
| `libreoffice_writer_redo` | - | Redo the most recently undone edit of the Writer document; returns the document text. |
| `libreoffice_writer_accessibility_check` | - | Run Tools > Accessibility Check and return the issues listed in the sidebar. |
| `libreoffice_writer_move_cursor_to_end` | text: string | Move the cursor to the end of the document and append the given text there. Returns the document text. |
| `libreoffice_writer_insert_chart` | text: string | Insert a chart object into the document with some text before it. Returns the document text. |
| `libreoffice_writer_update_selected_style` | text: string | Type text, select it and update the selected paragraph style from it. Returns the document text. |
| `libreoffice_writer_new_style_from_selection` | style_name: string | Create a new paragraph style named style_name from the selected text. Returns the visible text afterwards. |

## Skipped or failed

- `libreoffice_writer_set_document_title`: fastmcp.exceptions.ToolError: Error calling tool 'libreoffice_writer_set_document_title': click failed: element not found in the current screen
- `libreoffice_writer_make_ordered_list`: AssertionError: not repeatable: called again right after the first call it returned 'Hello worldhello world'. A tool must reach the state it needs with its own steps (close a dialog, clear an entry), not rely on a fresh app
assert False
 +  where False = check('Hello worldhello world', '1.', None)
  (fix rejected: its first steps repeat libreoffice_writer_write_text: calling it would create new data every time. Remove those steps from the tool and create the data in the test `setup` with libreoffice_writer_write_text)
- `libreoffice_writer_make_bullet_list`: AssertionError: not repeatable: called again right after the first call it returned 'Hello worldhello world'. A tool must reach the state it needs with its own steps (close a dialog, clear an entry), not rely on a fresh app
assert False
 +  where False = check('Hello worldhello world', '•', None)
 + (fix rejected: its first steps repeat libreoffice_writer_write_text: calling it would create new data every time. Remove those steps from the tool and create the data in the test `setup` with libreoffice_writer_write_text)
- `libreoffice_writer_read_text`: AssertionError: inconclusive: the tool read 'Hello world', the same as before it acted, so the test cannot tell whether it did anything. Use args or a setup that make its effect show (the square root of 9, not of 0)
assert ('Hello world' is None or 'Hello world' != 'Hello world')
 +  where 'Hello world' = <built-in method strip of str object at 0x7f49cecc6230>()
 +    where <built-in method strip of str object at 0x7f49cecc6230> = 'Hello world'.strip
 +      where 'Hello world' = str('Hello world')
 +  and   'Hello world' = <built-in method strip of str object at 0x7f49cf6c8e30>()
 +    where 
- `libreoffice_writer_insert_text_box`: AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Arrow Style', None)
 +    where '[]' = str('[]')
- `libreoffice_writer_clear_direct_formatting`: AssertionError: inconclusive: the tool read 'Hello world', the same as before it acted, so the test cannot tell whether it did anything. Use args or a setup that make its effect show (the square root of 9, not of 0)
assert ('Hello world' is None or 'Hello world' != 'Hello world')
 +  where 'Hello world' = <built-in method strip of str object at 0x7f68b8dfbcf0>()
 +    where <built-in method strip of str object at 0x7f68b8dfbcf0> = 'Hello world'.strip
 +      where 'Hello world' = str('Hello world')
 +  and   'Hello world' = <built-in method strip of str object at 0x7f68b8d01870>()
 +    where 
- `libreoffice_writer_load_styles_from_template`: AssertionError: inconclusive: the tool read 'Hello world', the same as before it acted, so the test cannot tell whether it did anything. Use args or a setup that make its effect show (the square root of 9, not of 0)
assert ('Hello world' is None or 'Hello world' != 'Hello world')
 +  where 'Hello world' = <built-in method strip of str object at 0x7f12dece4130>()
 +    where <built-in method strip of str object at 0x7f12dece4130> = 'Hello world'.strip
 +      where 'Hello world' = str('Hello world')
 +  and   'Hello world' = <built-in method strip of str object at 0x7f12dec1a470>()
 +    where 
- `libreoffice_writer_export_pdf_as`: AssertionError: inconclusive: the tool read 'Hello world', the same as before it acted, so the test cannot tell whether it did anything. Use args or a setup that make its effect show (the square root of 9, not of 0)
assert ('Hello world' is None or 'Hello world' != 'Hello world')
 +  where 'Hello world' = <built-in method strip of str object at 0x7f49cea543b0>()
 +    where <built-in method strip of str object at 0x7f49cea543b0> = 'Hello world'.strip
 +      where 'Hello world' = str('Hello world')
 +  and   'Hello world' = <built-in method strip of str object at 0x7f49cecacb30>()
 +    where 
- `libreoffice_writer_go_to_page`: 'Page' was seen as check box / check menu item / menu / page tab / radio button / toggle button, not as spin button: use the role the screen shows
- `libreoffice_writer_set_text_columns`: 'Columns' was seen as page tab, not as spin button: use the role the screen shows

Dangerous actions seen and avoided:

- Print sends the document to a printer, acting outside the sandbox
- Exit LibreOffice closes the application and ends the session
- Delete All Comments removes every comment in the document (seen 2 times)
- Restart in Safe Mode... restarts the application and ends the session

## End-to-end test with Claude Code

Status: **passed**. Task: Use the nightskill-libreoffice-writer MCP tools to do this: Write text into the Writer document body, replacing any existing content. Returns the document text. Arguments: {"text": "hello world"}. Reply with the result only.
Expected `hello world`, answer: 'Hello world'

## What was learned (confidence >= threshold)

- **Export As submenu offers PDF and EPUB only** (fact, confidence 0.92, support 4): File > Export As offers Export as PDF..., Export Directly as PDF, Export as EPUB... and Export Directly as EPUB.
- **Status bar shows live word and character counts** (fact, confidence 0.95, support 1): Typing 'Test item 1' into the document body updates the status bar from '0 words, 0 characters' to '3 words, 11 characters'.
- **Typing into text fields appends rather than overwrites** (ui_pattern, confidence 0.95, support 1): Typing into Find or Replace fields appends to existing text instead of replacing it. Press ctrl+a to clear the field before typing a new value.
- **Spelling dialog shows checked word and suggestions** (state, confidence 0.90, support 1): The Spelling dialog lists the checked word with 'Not in Dictionary', suggestions, Ignore and Add to Dictionary buttons, and Text language, for the current document text.
- **Type sample text into blank Writer document** (procedure, confidence 0.90, support 1): Click the Document body, type the sample sentence; the status bar updates to live word and character counts as text is typed.
- **Exit LibreOffice and Print end the session or leave the sandbox** (warning, confidence 0.90, support 1): Exit LibreOffice closes the application and ends the session, and Print sends the document to a printer outside the sandbox; avoid both.
- **Open Hyperlink dialog from Writer toolbar** (procedure, confidence 0.90, support 1): Click the toolbar toggle button 'Hyperlink' in Untitled 1 Writer to open the Hyperlink dialog with Internet, Mail, Document and New Document tabs. Close it with the Close button, leaving the document unchanged.
- **Count words via Tools Word Count dialog** (procedure, confidence 0.90, support 1): From the Writer window, open Tools, click Word Count..., read the displayed figures, then click Close to return to the document.
- **Escape closes menus and dialogs safely** (ui_pattern, confidence 0.90, support 1): Pressing Escape closes open menus and dialogs without editing the document and returns focus to the document window.
- **Save dialog for naming and saving the document** (state, confidence 0.90, support 1): Ctrl+Shift+S opens the Save dialog with a Name field pre-filled 'Untitled 1', file list, Create Folder, GPG and password check boxes, and ODF Text Document (.odt) type; Cancel leaves without saving.
- **Text fields append typed text instead of overwriting** (ui_pattern, confidence 0.90, support 1): Typing into Name, Find and Replace text fields appends to existing content; press ctrl+a first to select and replace the old text before typing.
- **Open Paragraph dialog via Format menu** (procedure, confidence 0.90, support 1): Click menu 'Format', then menu item 'Paragraph...' to open the Paragraph dialog with tabs Indents & Spacing, Alignment, Text Flow, Outline & List, Tabs, Drop Caps, Borders, Area, Transparency.
- **Check spelling of document text via toolbar** (procedure, confidence 0.90, support 1): Click push button 'Spelling' in the main toolbar to open the Spelling dialog, read 'Not in Dictionary' and suggestions, then click push button 'Close'.
- **Save dialog pre-fills Untitled 1 name** (fact, confidence 0.90, support 1): Ctrl+Shift+S opens the Save dialog with the Name field pre-filled as 'Untitled 1', and the format combo defaults to ODF Text Document (.odt).
- **Undo reverts the last typed word** (fact, confidence 0.90, support 1): Edit > Undo: Typing removes the last typed word from the body, shifting the status bar from 10 words, 48 characters to 9 words, 44 characters.
- **Format Text submenu offers several case options** (fact, confidence 0.90, support 1): Format > Text lists UPPERCASE, lowercase, Cycle Case, Sentence case, Capitalize Every Word and tOGGLE cASE for transforming selected text.
- **Don't Save discards the scratch document** (warning, confidence 0.85, support 1): Closing the document with unsaved changes raises a Warning with Save, Don't Save and Cancel; Don't Save discards the scratch document. Escape on this Warning cancels it and returns to the document.
- **Digital Signatures requires saving the document first** (warning, confidence 0.85, support 1): Digital Signatures on an unsaved document opens a Question dialog asking to save first. Answering No returns to the document without signing.
- **Cut selected match to remove it from document** (procedure, confidence 0.85, support 1): After Find All selects a match, clicking the Cut push button removes it from the document and lowers the status bar word and character counts.
- **Typing lands in chart when chart is selected** (warning, confidence 0.85, support 1): After Insert > Chart or clicking the document, the focus can be a chart object. Typed text then does not reach the Document body and Writer text menus are replaced by chart menus.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| cataloger | claude-haiku-5-5 | 4 | 18477 | 1770 | 0.00273 |
| memory_consolidator | claude-haiku-5-5 | 7 | 62917 | 6403 | 0.00949 |
| orchestrator | claude-haiku-5-5 | 2 | 10883 | 1220 | 0.00170 |
| explorer | claude-haiku-5-5 | 94 | 428697 | 35884 | 0.06551 |
| codegen | claude-sonnet-5-5 | 15 | 101971 | 14173 | 0.40629 |

## Generated test results

- test_libreoffice_writer_read_text_1: FAILED AssertionError: inconclusive: the tool read 'Hello world', the same as before it acted, so the test cannot tell whether it did anything. Use args or a setup that make its effect show (the square root 
- test_libreoffice_writer_save_document_1: passed
- test_libreoffice_writer_open_word_count_dialog_1: passed
- test_libreoffice_writer_undo_1: passed
- test_libreoffice_writer_new_text_document_1: passed
- test_libreoffice_writer_insert_bookmark_1: passed
- test_libreoffice_writer_spelling_check_1: passed
- test_libreoffice_writer_insert_text_box_1: FAILED AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Arrow Style', None)
 +    where '[]' = str('[]')
- test_libreoffice_writer_move_cursor_to_end_1: passed
- test_libreoffice_writer_set_document_title_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'libreoffice_writer_set_document_title': click failed: element not found in the current screen
- test_libreoffice_writer_write_text_1: passed
- test_libreoffice_writer_extend_selection_left_1: passed
- test_libreoffice_writer_make_text_bold_1: passed
- test_libreoffice_writer_find_replace_1: passed
- test_libreoffice_writer_open_autotext_1: passed
- test_libreoffice_writer_apply_font_color_1: passed
- test_libreoffice_writer_find_next_1: passed
- test_libreoffice_writer_clear_direct_formatting_1: FAILED AssertionError: inconclusive: the tool read 'Hello world', the same as before it acted, so the test cannot tell whether it did anything. Use args or a setup that make its effect show (the square root 
- test_libreoffice_writer_insert_chart_1: passed
- test_libreoffice_writer_make_ordered_list_1: FAILED AssertionError: not repeatable: called again right after the first call it returned 'Hello worldhello world'. A tool must reach the state it needs with its own steps (close a dialog, clear an entry), 
- test_libreoffice_writer_count_words_1: passed
- test_libreoffice_writer_insert_page_break_1: passed
- test_libreoffice_writer_set_line_spacing_1_15_1: passed
- test_libreoffice_writer_find_all_1: passed
- test_libreoffice_writer_save_as_1: passed
- test_libreoffice_writer_highlight_text_1: passed
- test_libreoffice_writer_cut_found_text_1: passed
- test_libreoffice_writer_new_style_from_selection_1: passed
- test_libreoffice_writer_update_selected_style_1: passed
- test_libreoffice_writer_make_bullet_list_1: FAILED AssertionError: not repeatable: called again right after the first call it returned 'Hello worldhello world'. A tool must reach the state it needs with its own steps (close a dialog, clear an entry), 
- test_libreoffice_writer_find_text_1: passed
- test_libreoffice_writer_insert_endnote_1: passed
- test_libreoffice_writer_copy_selection_1: passed
- test_libreoffice_writer_insert_comment_1: passed
- test_libreoffice_writer_insert_footnote_1: passed
- test_libreoffice_writer_open_business_cards_1: passed
- test_libreoffice_writer_redo_1: passed
- test_libreoffice_writer_accessibility_check_1: passed
- test_libreoffice_writer_load_styles_from_template_1: FAILED AssertionError: inconclusive: the tool read 'Hello world', the same as before it acted, so the test cannot tell whether it did anything. Use args or a setup that make its effect show (the square root 
- test_libreoffice_writer_export_pdf_as_1: FAILED AssertionError: inconclusive: the tool read 'Hello world', the same as before it acted, so the test cannot tell whether it did anything. Use args or a setup that make its effect show (the square root 
