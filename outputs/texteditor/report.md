# nightskill report: Mousepad

- Run: `texteditor-12101351-3b1b`  
- Generated: 2026-12-10T15:05:46+00:00  
- Run cost: $0.0266 (budget $0.30)  
- App graph: 10 screens, 38 actions (11 marked dangerous)

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `texteditor_write_text` | text: string | Use to write text into the Mousepad document body. Clears existing content first, then types the given text into the editor. Returns the document text read back from the editor. |
| `texteditor_save_as` | file_path: string | Use to save the current untitled Mousepad document to a file path via the Save As dialog. Returns the window title after saving. |

## Skipped or failed

- `texteditor_find_and_replace_first`: AssertionError: got 'Replace'
assert False
 +  where False = check('Replace', 'pear banana apple', None)
 +    where 'Replace' = str('Replace')
- `texteditor_count_occurrences`: AssertionError: got 'Search for: | Replace with: | Search direction: | 0 occurrences'
assert False
 +  where False = check('Search for: | Replace with: | Search direction: | 0 occurrences', '2 occurrences', None)
 +    where 'Search for: | Replace with: | Search direction: | 0 occurrences' = str('Search for: | Replace with: | Search direction: | 0 occurrences')
- `texteditor_read_text`: read of an element needs its role

Dangerous actions seen and avoided:

- DANGEROUS, not performed: Cancel discards the save; only use it to leave without saving
- click menu 'Edit' -> opened screen 'Untitled 1 - Mousepad'; no visible change
- DANGEROUS, not performed: Delete Selection removes text
- DANGEROUS, not performed: Delete Line removes text
- DANGEROUS, not performed: Preferences opens settings; do not change them while exploring
- DANGEROUS, not performed: 'Replace all in:' may replace text across the whole document; only use on scratch text
- DANGEROUS, not performed: Replace all in can rewrite text across the document
- DANGEROUS, not performed: Yes restores previous session data, which may alter the editor state; not needed for the probe
- DANGEROUS, not performed: File menu may contain Quit and other file-changing items; open only to record, do not activate destructive items
- DANGEROUS, not performed: Name field could be used to create a real file if Save were pressed
- DANGEROUS, not performed: Replace all in can rewrite the whole document; not required by this objective

## End-to-end test with Claude Code

Skipped: the `claude` CLI is not installed on this machine.

## What was learned (confidence >= threshold)

- **Escape closes open menus** (ui_pattern, confidence 0.99, support 11): Pressing Escape closes an open menu without performing its action, as done with the File menu.
- **Escape closes open menus and dialogs** (ui_pattern, confidence 0.99, support 8): Pressing Escape closes an open menu or dialog without applying any change, returning to the main calculator window.
- **Ctrl+S opens Save As dialog for untitled document** (state, confidence 0.98, support 5): In Mousepad, Ctrl+S on an untitled document opens the Save As dialog with a Name field (focused), places sidebar, Encoding combo (Default UTF-8) and file type combo (Text Files).
- **Mousepad menu bar contents** (fact, confidence 0.96, support 4): Mousepad's menu bar offers File, Edit, Search, View, Document and Help.
- **Count search term occurrences in document** (procedure, confidence 0.94, support 4): Open Find and Replace, type the term into 'Search for', read the occurrence status text, then click push button 'Close'. Empty documents show '0 occurrences'.
- **Save As dialog is a file naming prompt** (state, confidence 0.94, support 4): Save As shows a Name field and folder sidebar; Cancel or Escape returns to the untitled document without saving anything.
- **Save untitled Mousepad document via Save As dialog** (procedure, confidence 0.94, support 3): Type the body text, press Ctrl+S to open Save As, type a path such as ~/Documents/name.txt into the Name field, then click Save.
- **Typing goes into the Mousepad document body** (fact, confidence 0.94, support 3): Typing text into an untitled Mousepad document places it directly in the editor body, and the typed text is readable from the accessibility tree.
- **Find and Replace dialog purpose and controls** (state, confidence 0.94, support 3): Find and Replace opens from Search menu and has Search for and Replace with combo boxes, direction combo, Wrap around checked, Match case, Match whole word, Regular expression, Replace all in, and Find, Replace, Close buttons.
- **Replace all in can rewrite document text** (warning, confidence 0.89, support 3): The Replace all in option in Find and Replace can rewrite text across the whole document; test only on scratch text.
- **Escape or Cancel closes dialogs without applying** (ui_pattern, confidence 0.84, support 3): In this app Escape and the Cancel or Close buttons dismiss dialogs and discard their pending action, returning focus to the editor window.
- **Unsaved changes shown by window title asterisk** (fact, confidence 0.92, support 2): After typing into an untitled Mousepad document the title becomes '*Untitled 1 - Mousepad', the leading asterisk marking unsaved changes.
- **Edit menu contains destructive delete items** (warning, confidence 0.92, support 2): The Edit menu in Mousepad includes Delete Selection and Delete Line, which remove text. Open it only to record items and avoid clicking them.
- **Cancel in Save As discards the save** (warning, confidence 0.92, support 2): The Save As dialog's Cancel button discards the save; use it only to leave without saving the document.
- **Replace button rewrites document text immediately** (warning, confidence 0.87, support 2): Clicking Replace in Find and Replace changes the document body at once (e.g. 'apple banana apple' became 'pear banana apple'); it is not a preview.
- **Clicking a menu bar item opens its dropdown** (ui_pattern, confidence 0.82, support 2): Activating a top-level menu bar entry opens its dropdown list of items, which can be inspected before choosing one.
- **Ctrl+F may fail when Save As is open** (procedure, confidence 0.77, support 2): If a Save As dialog is active, Ctrl+F lands in its Search field instead of opening Find and Replace; close Save As first, then press Ctrl+F.
- **Close button dismisses dialog without applying** (ui_pattern, confidence 0.72, support 2): In dialogs, a Close button typically dismisses the window; here it discards pending changes rather than saving them.
- **Ctrl+S commonly triggers save** (ui_pattern, confidence 0.72, support 2): In desktop text editors, Ctrl+S is the standard shortcut to save; for untitled documents it prompts for a file location.
- **Close button returns focus to editor window** (fact, confidence 0.90, support 1): Clicking push button 'Close' dismisses Find and Replace without changes and returns focus to the 'Untitled 1 - Mousepad' main window.
- **Open Save As and cancel without saving** (procedure, confidence 0.90, support 1): Type text into the document body, press Ctrl+S to open the Save As dialog, then press Escape or Cancel to close it without saving.
- **Open Find and Replace from Search menu** (procedure, confidence 0.90, support 1): Click the menu 'Search', then click the menu item 'Find and Replace...' to open the Find and Replace dialog.
- **Replace one match at a time in Find and Replace** (procedure, confidence 0.90, support 1): Enter the search term in Search for and the replacement in Replace with, then press Replace (single) repeatedly; each press changes one occurrence and keeps the dialog open.
- **Replace only the first match in Mousepad** (procedure, confidence 0.90, support 1): Type text in the document, open Search menu, choose Find and Replace..., enter Search for term, enter Replace with, then click Replace once to change only the first occurrence.
- **Search for field shows live occurrence count** (fact, confidence 0.90, support 1): Typing a term into the Search for combo box immediately displays the number of matches, e.g. '2 occurrences' for 'apple' in 'apple banana apple'.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| codegen | claude-haiku-5-5 | 3 | 29884 | 3747 | 0.00486 |
| memory_consolidator | claude-haiku-5-5 | 14 | 36120 | 7751 | 0.00749 |
| orchestrator | claude-haiku-5-5 | 4 | 13105 | 1721 | 0.00217 |
| l0_promoter | claude-haiku-5-5 | 1 | 2028 | 248 | 0.00033 |
| explorer | claude-haiku-5-5 | 24 | 63569 | 9424 | 0.01176 |

## Generated test results

- test_texteditor_write_text_1: passed
- test_texteditor_write_text_2: passed
- test_texteditor_find_and_replace_first_1: FAILED AssertionError: got 'Replace'
assert False
 +  where False = check('Replace', 'pear banana apple', None)
 +    where 'Replace' = str('Replace')
- test_texteditor_count_occurrences_1: FAILED AssertionError: got 'Search for: | Replace with: | Search direction: | 0 occurrences'
assert False
 +  where False = check('Search for: | Replace with: | Search direction: | 0 occurrences', '2 occurre
- test_texteditor_save_as_1: passed
