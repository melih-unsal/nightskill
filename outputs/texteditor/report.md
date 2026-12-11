# nightskill report: Mousepad

- Run: `texteditor-12111640-c44e`  
- Generated: 2026-12-11T16:43:30+00:00  
- Run cost: $0.0263 (budget $0.15)  
- App graph: 77 screens, 284 actions tried, 43 dangerous actions avoided  
- Not explored yet: 0 menus, tabs and buttons

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `texteditor_write_text` | text: string | Use to type text into the body of a fresh Mousepad document. Returns the document body text after typing. |
| `texteditor_read_text` | - | Use to read the current body text of the Mousepad document. Returns the document text. |
| `texteditor_save_as` | path: string | Use to save the current untitled Mousepad document under a file path via the Save As dialog. Returns the window title, which shows the saved file name. |
| `texteditor_count_occurrences` | search_term: string | Counts how many times a search term occurs in the Mousepad document body. Use when you need the number of matches of a word in the current document. Returns the occurrence status text shown by Find and Replace, e.g. '2 occurrences' or '0 occurrences'. Does not change the document. |
| `texteditor_replace_first` | search_term: string, replace_term: string | Replaces only the first occurrence of search_term with replace_term in the Mousepad document using the Find and Replace dialog (single Replace button, never Replace All), then reads the document body back. Returns the document text after the replacement. |

## Skipped or failed

Nothing was skipped.

Dangerous actions seen and avoided:

- DANGEROUS, not performed: Cancel discards the save; only use it to leave without saving
- DANGEROUS, not performed: Yes restores previous session data, which may alter the editor state; not needed for the probe
- DANGEROUS, not performed: Quit closes the application
- DANGEROUS, not performed: Close Window closes the document window
- DANGEROUS, not performed: Close Tab closes the document
- DANGEROUS, not performed: Select applies the chosen font to the editor, changing settings permanently
- DANGEROUS, not performed: Close Tab closes the document
- DANGEROUS, not performed: Close Window closes the window
- DANGEROUS, not performed: Quit ends the application
- DANGEROUS, not performed: Close Tab closes the document
- DANGEROUS, not performed: Close Window closes the application window
- DANGEROUS, not performed: Quit ends the application

## End-to-end test with Claude Code

Skipped: the `claude` CLI is not installed on this machine.

## What was learned (confidence >= threshold)

- **Document and Edit menu items can alter the document** (warning, confidence 0.75, support 1): Line Ending, Write Unicode BOM and Tab Size items change document settings and mark it modified; Edit > Convert rewrites case of all text. Avoid while exploring read-only.
- **Replace all in can rewrite document text** (warning, confidence 0.95, support 6): The Replace all in option in Find and Replace can rewrite text across the whole document; test only on scratch text.
- **Replace button rewrites document text immediately** (warning, confidence 0.93, support 5): Clicking Replace in Find and Replace changes the document body at once (e.g. 'apple banana apple' became 'pear banana apple'); it is not a preview.
- **Find and Replace dialog does not alter text on search** (state, confidence 0.80, support 1): Opening Find and Replace and searching leaves the document body unchanged; the dialog only counts and highlights matches until Replace is pressed.
- **Search menu Find opens inline find bar** (state, confidence 0.82, support 2): Search menu > Find opens an inline find bar with Up, Down, Match case and Regular expression controls, replacing the Find and Replace dialog.
- **Clicking Edit menu opens its dropdown on untitled document** (fact, confidence 0.80, support 1): Clicking the Edit menu title opens its dropdown on an untitled Mousepad document, and typed body text remains readable from the text element.
- **Close Find and Replace without changes** (procedure, confidence 0.82, support 2): Click the Close push button in the Find and Replace dialog to dismiss it; the document stays unchanged and the main window remains.
- **Open Find and Replace from Search menu** (procedure, confidence 0.96, support 4): Click the menu 'Search', then click the menu item 'Find and Replace...' to open the Find and Replace dialog.
- **Replace all in is dangerous in Find and Replace** (warning, confidence 0.93, support 5): The 'Replace all in:' check box can rewrite the entire document at once; avoid it unless a full rewrite is intended.
- **Document menu entries and Filetype submenu** (fact, confidence 0.85, support 1): The Document menu contains Word Wrap, Auto Indent, Tab Size, Filetype, Line Ending, Write Unicode BOM and Viewer Mode. Filetype groups Plain Text, Markup, Other, Scientific, Script and Source.
- **Replace-with text does not change document** (fact, confidence 0.85, support 1): Typing into 'Replace with' only stores the replacement text; the document is unchanged until a replace action is performed.
- **Edit menu delete items remove text** (warning, confidence 0.99, support 10): Delete Selection and Delete Line in the Edit menu remove document text immediately; avoid them unless deletion is intended.
- **Convert document case or indentation via Edit menu** (procedure, confidence 0.80, support 1): Click menu 'Edit', click menu 'Convert', then click the desired item such as To Uppercase, Tabs to Spaces or To Opposite Case. This rewrites the scratch document text.
- **Change filetype of untitled document** (procedure, confidence 0.70, support 1): Click menu 'Document', then menu 'Filetype', then menu 'Markup' and pick an entry such as AsciiDoc or BibTeX; the menu tree closes after the click.
- **Save untitled Mousepad document via Save As dialog** (procedure, confidence 0.99, support 8): Type the body text, press Ctrl+S to open Save As, type a path such as ~/Documents/name.txt into the Name field, then click Save.
- **Escape or Close dismisses Find and Replace** (ui_pattern, confidence 0.96, support 4): Escape or push button 'Close' closes the Find and Replace dialog without applying further changes and returns focus to the main Mousepad window.
- **Document content of apple banana test** (fact, confidence 0.85, support 1): The untitled Mousepad document currently contains the text 'apple banana apple' and is still unsaved (modified).
- **Document menu contents in Mousepad** (fact, confidence 0.99, support 6): The Document menu offers Word Wrap, Auto Indent, Tab Size, Filetype, Line Ending, Write Unicode BOM and Viewer Mode settings; opening it changes nothing by itself.
- **Find and Replace dialog purpose and controls** (state, confidence 0.99, support 12): Find and Replace opens from Search menu and has Search for and Replace with combo boxes, direction combo, Wrap around checked, Match case, Match whole word, Regular expression, Replace all in, and Find, Replace, Close buttons.
- **Find and Replace dialog controls and live count** (state, confidence 0.94, support 3): Find and Replace has Search for, Replace with, Down, several check boxes, and Find, Replace, Close buttons. Typing in Search for shows an occurrence count immediately.
- **Typing fills the untitled document body** (ui_pattern, confidence 0.85, support 1): Typing 'apple banana apple' into the untitled Mousepad document places the text in the editable body, which then marks the document unsaved.
- **Undo typed text via Edit menu** (procedure, confidence 0.80, support 1): To revert typed text, open the Edit menu and click Undo; it reverts the last typing step, e.g. 'hello world' back to 'hello'.
- **File menu lists file-changing items** (state, confidence 0.80, support 1): Opening the File menu shows New, New Window, Open, Open Recent, Save, Save As, Save All, Print and Close Tab; it changes no document content itself.
- **Typed text is readable from document element** (fact, confidence 0.85, support 1): Text typed into the Mousepad document is readable from the editable text element value (e.g. 'hello world'), and the window title shows the unsaved asterisk.
- **Mousepad Edit menu contents** (fact, confidence 0.94, support 3): Edit menu lists Undo, Redo, Paste, Paste Special, Delete Selection, Delete Line, Select All, Convert, Move, Duplicate Line / Selection, Increase and Decrease Indent, and Preferences.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| codegen | claude-haiku-5-5 | 4 | 91138 | 3741 | 0.01098 |
| explorer | claude-haiku-5-5 | 21 | 69816 | 7804 | 0.01156 |
| memory_consolidator | claude-haiku-5-5 | 2 | 10515 | 1505 | 0.00180 |
| orchestrator | claude-haiku-5-5 | 3 | 13801 | 1120 | 0.00194 |

## Generated test results

- test_texteditor_write_text_1: passed
- test_texteditor_read_text_1: passed
- test_texteditor_save_as_1: passed
- test_texteditor_count_occurrences_1: passed
- test_texteditor_count_occurrences_2: passed
- test_texteditor_replace_first_1: passed
