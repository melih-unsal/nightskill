# nightskill report: AbiWord

- Run: `abiword-12142221-24a1`  
- Generated: 2026-12-14T22:34:17+00:00  
- Run cost: $0.1672 (budget $0.45)  
- App graph: 49 screens, 152 actions tried, 2 dangerous actions avoided  
- Not explored yet: 52 menus, tabs and buttons (menu 'Triple', page tab 'Annotation', page tab 'Bookmark', page tab 'Position', page tab 'RDF Link' and 47 more)

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `abiword_word_count` | - | Count the words in the current document using Tools > Word Count. Returns the dialog text with the statistics, then closes the dialog. |
| `abiword_toggle_bold` | - | Toggle the Bold formatting button and return the window title, which shows the modified mark. |
| `abiword_toggle_italic` | - | Toggle the Italic formatting button and return the window title, which shows the modified mark. |
| `abiword_toggle_underline` | - | Toggle the Underline formatting button and return the window title, which shows the modified mark. |
| `abiword_write_text` | text: string | Write text into the document body and return the word count shown by the Word Count dialog as confirmation. |

## Skipped or failed

- `abiword_find_text_dialog`: AssertionError: inconclusive: the tool read 'Untitled1', the same as before it acted, so the test cannot tell whether it did anything. Use args or a setup that make its effect show (the square root of 9, not of 0)
assert ('Untitled1' is None or 'Untitled1' != 'Untitled1')
 +  where 'Untitled1' = <built-in method strip of str object at 0x7f24b5a9b5f0>()
 +    where <built-in method strip of str object at 0x7f24b5a9b5f0> = 'Untitled1'.strip
 +      where 'Untitled1' = str('Untitled1')
[+3 more lines; full report in element text]
- `abiword_undo_last_edit`: fastmcp.exceptions.ToolError: Error calling tool 'abiword_find_replace': click failed: element not found in the current screen
- `abiword_spellcheck_status`: fastmcp.exceptions.ToolError: Error calling tool 'abiword_spellcheck_status': click failed: element not found in the current screen
- `abiword_find_replace`: fastmcp.exceptions.ToolError: Error calling tool 'abiword_find_replace': click failed: element not found in the current screen (fix rejected: its test expects only '2' in all the visible text, which is there whatever the tool did: expect a longer, specific result)
- `abiword_save_as`: fastmcp.exceptions.ToolError: Error calling tool 'abiword_save_as': type failed: element not found in the current screen

Dangerous actions seen and avoided:

- OK would apply a revision mark to the document, changing it beyond the task
- New Revision starts revision tracking for the document, changing its state beyond the task

## End-to-end test with Claude Code

Status: **failed**. Task: Use the nightskill-abiword MCP tools to do this: Count the words in the current document using Tools > Word Count. Returns the dialog text with the statistics, then closes the dialog. Arguments: {}. Reply with the result only.
Expected `Words`, answer: 'The Word Count dialog returned, but the statistic values are blank. The only populated fields are "Page: 1/1", "Untitled1" (the document name), and a bare "1" that may be the line count. Word, paragraph, and character counts are missing, so I can\'t report a word count.'

## What was learned (confidence >= threshold)

- **Word Count reports document statistics** (fact, confidence 0.90, support 1): Tools > Word Count... opens a dialog listing words, paragraphs, and characters; it shows 0 for an empty document and is closed with the Close push button.
- **Replace every occurrence of a word** (procedure, confidence 0.90, support 1): Press Ctrl+H, set Find what and Replace with fields, then click Replace All. An Information dialog reports the count; dismiss it with OK.
- **Document windows open via the New push button** (fact, confidence 0.90, support 1): Clicking push button 'New' on the main window opens a new blank document window titled Untitled2, with a font size field showing 12.
- **Edit menu lists Find and Replace items** (fact, confidence 0.90, support 1): The Edit menu contains Paste, Paste Unformatted, Clear, Select All, Find..., Replace..., Go To..., and Preferences..., giving access to search.
- **Replace All reports replacement count in dialog** (fact, confidence 0.90, support 1): Replace All shows an Information dialog stating the number of replacements made, e.g. 'has made 1 replacements', closed with OK.
- **Edit menu offers Undo and search entries** (fact, confidence 0.90, support 1): The Edit menu lists Undo, Paste, Paste Unformatted, Clear, Select All, Find..., Replace..., Go To... and Preferences...; Undo changes to Redo after use.
- **Replace a word throughout the document** (procedure, confidence 0.85, support 1): Press ctrl+h to open the Replace dialog, type the search term in Find what, type the replacement in Replace with, then click Replace All. An Information dialog reports the replacement count; click OK.
- **Bold toggle marks document modified** (ui_pattern, confidence 0.85, support 1): Clicking the Bold toggle button makes it checked and adds an asterisk to the title, marking the document as having unsaved changes.
- **Escape unreliable for dialogs in AbiWord** (warning, confidence 0.85, support 1): Escape did not close the Word Count dialog or the Untitled1 window menus reliably. Use the dialog's Close push button instead.
- **Open Find and Replace with Ctrl+H** (procedure, confidence 0.85, support 1): Press ctrl+h in a document window to open the Replace dialog with Find what and Replace with fields, Reverse find, Whole word, Match case, Replace All, Find and Replace, Find and Close.
- **Escape closes open menus and returns focus** (ui_pattern, confidence 0.85, support 1): Pressing Escape while a menu is open closes its items and returns focus to the document window, leaving the screen otherwise unchanged.
- **Close push buttons dismiss dialogs reliably** (ui_pattern, confidence 0.85, support 1): Dialogs such as Word Count, Edit document RDF, and Replace expose a Close push button that returns focus to the Untitled1 document window.
- **Insert menu lists insertable objects** (fact, confidence 0.85, support 1): The Insert menu offers Break, Header, Footer, Table, Text Box, Table of Contents, Footnote, Endnote, Symbol, Page Numbers, Date and Time, Field, Bookmark, RDF Link, Mail Merge Field, File, Clip Art and Picture.
- **Find dialog is a search-only window** (state, confidence 0.85, support 1): Edit > Find... opens a Find dialog with a Find what field and Reverse find, Whole word and Match case check boxes; it has Close and Help buttons only.
- **Save File As dialog for naming and locating files** (state, confidence 0.85, support 1): Save File As shows a focused Name field, sidebar locations (Home, Desktop, Other Locations), a Documents table and a file type combo defaulting to AbiWord (.abw).
- **Save a new document under a chosen name** (procedure, confidence 0.80, support 1): Click the Save push button, type the file name into the focused Name field, then click Save in the Save File As dialog; the title loses its asterisk and shows the new name.
- **Mark Revisions OK applies revision marks** (warning, confidence 0.80, support 1): In the Mark Revisions dialog, push button OK would apply a revision mark to the document, changing it beyond the task; Cancel leaves the document unchanged.
- **Replace dialog keeps fields after replacing** (state, confidence 0.80, support 1): After Replace All the Replace dialog stays open with Find what and Replace with fields still holding the typed words; Close returns to the document.
- **Typing into body lost without body focus** (warning, confidence 0.80, support 1): Typing into the document body did not register unless the body was focused first; text was lost and the Word Count stayed at 0. Click or focus the body before typing.
- **Replace dialog offers Replace All and Find controls** (fact, confidence 0.80, support 1): The Replace dialog has Find what and Replace with fields, check boxes Reverse find, Whole word, Match case, and buttons Replace All, Find and Replace, and Find.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| orchestrator | claude-haiku-5-5 | 3 | 12566 | 1695 | 0.00210 |
| explorer | claude-haiku-5-5 | 78 | 207635 | 26039 | 0.03748 |
| codegen | claude-sonnet-5-5 | 6 | 31307 | 4345 | 0.12011 |
| memory_consolidator | claude-haiku-5-5 | 6 | 48119 | 5349 | 0.00749 |

## Generated test results

- test_abiword_write_text_1: passed
- test_abiword_word_count_1: passed
- test_abiword_find_replace_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'abiword_find_replace': click failed: element not found in the current screen
- test_abiword_save_as_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'abiword_save_as': type failed: element not found in the current screen
- test_abiword_find_text_dialog_1: FAILED AssertionError: inconclusive: the tool read 'Untitled1', the same as before it acted, so the test cannot tell whether it did anything. Use args or a setup that make its effect show (the square root of
- test_abiword_undo_last_edit_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'abiword_find_replace': click failed: element not found in the current screen
- test_abiword_toggle_bold_1: passed
- test_abiword_toggle_italic_1: passed
- test_abiword_toggle_underline_1: passed
- test_abiword_spellcheck_status_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'abiword_spellcheck_status': click failed: element not found in the current screen
