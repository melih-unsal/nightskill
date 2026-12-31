# nightskill report: PDF Studio Viewer

- Run: `pdf-studio-v-12310509-9140`  
- Generated: 2026-12-31T07:24:13+00:00  
- Run cost: $0.3860 (budget $0.44)  
- App graph: 28 screens, 117 actions tried, 2 dangerous actions avoided  
- Not explored yet: 51 menus, tabs and buttons (menu item 'Cover', menu item 'Facing', push button 'Additional Metadata', push button 'Embed fonts', push button 'Previous Occurrence' and 46 more)

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `pdf_studio_viewer_search_text` | term: string | Finds a word or phrase in the open PDF using Advanced Search and returns the number of occurrences found. Returns the occurrence count text, such as '1 Text Occurrence'. |
| `pdf_studio_viewer_read_page_size` | - | Reads the page size of the open PDF as shown in the viewer's status bar, such as 8.26 x 11.69 in. Returns the size text; call pdf_studio_viewer_open_pdf first when the document is not the one open. |
| `pdf_studio_viewer_set_zoom` | zoom: number | Sets the zoom of the open document to a given percentage. Returns the zoom value now shown in the Zoom To field. |
| `pdf_studio_viewer_read_document_properties` | - | Opens File > Properties for the open document, reads its General tab fields, and closes the dialog again. |
| `pdf_studio_viewer_rotate_right` | - | Rotates the view of the open page clockwise, one click per call. Returns the zoom value now shown in the Zoom To field. |
| `pdf_studio_viewer_go_to_page` | page_number: integer | Moves the view of the open PDF to the given page by typing its number into the Page Number field. Returns the page counter text, such as '2 of 3', so the agent can confirm which page is shown. |
| `pdf_studio_viewer_set_page_layout` | layout: string | Sets the page layout of the open PDF (Single, Single Continuous, Facing, Facing Continuous, Cover, Cover Continuous) through the Layout menu. Returns 'checked' when the chosen layout is the one now set in the menu. |

## Skipped or failed

- `pdf_studio_viewer_open_pdf`: no supporting evidence from confident knowledge
- `pdf_studio_viewer_rotate_page`: parameter direction is never used by a step, so the value a caller gives is ignored: put {direction} where the steps type or click it (click_each_char for a keypad), or drop the parameter

Wanted but not built (not enough evidence yet):

- go to a page of the document by its number and read which page is shown: page number field and Right/Left buttons are unreliable in the exploration
- read the page size and PDF version: not shown in the labeled fields of the explored Document Properties tabs
- find a document by part of its name: no evidence for a Find Document flow in the explored screens

Dangerous actions seen and avoided:

- Exit ends the session
- Send sends the document outside the sandbox

## End-to-end test with Claude Code

Status: **failed**. Task: Use the nightskill-pdf-studio-viewer MCP tools to do this: Finds a word or phrase in the open PDF using Advanced Search and returns the number of occurrences found. Returns the occurrence count text, such as '1 Text Occurrence'. Arguments: {"term": "Total"}. Reply with the result only.
Expected `1 Text Occurrence`, answer: '1 Text Occurrences'

## What was learned (confidence >= threshold)

- **Right and Left buttons change zoom, not rotation** (ui_pattern, confidence 0.92, support 2): The Right and Left push buttons toggle the Zoom To value between 134.6% and 95.2%. They do not rotate the page and should not be used for rotation.
- **Search text in PDF via Advanced Search dialog** (procedure, confidence 0.92, support 2): Click Search, then Advanced Search, type the word into 'Word or phrase', press Search in the dialog. The display reports the '<n> Text Occurrences' count and the matched line; Close returns to the viewer.
- **Open the Layout menu from the toolbar** (procedure, confidence 0.82, support 2): Click the Layout push button on the toolbar; a menu opens listing Single, Single Continuous, Facing, Facing Continuous, Cover and Cover Continuous.
- **Exit and Send end session or leave the app** (warning, confidence 0.82, support 2): The File menu lists Send and Exit, which leave the sandbox or end the session; they should not be used.
- **Set zoom percentage by typing in Zoom To** (procedure, confidence 0.90, support 1): Type the percentage into the 'Zoom To' field and press Return; the field then reads the new value and the page zooms to it. Tested with 150.
- **Find Tools opens unwanted Xodo news window** (warning, confidence 0.90, support 1): Clicking push button 'Find Tools' opens the Qoppa Software News window, not a find tool. Its OK button returns to invoice.pdf. The user rules this window out of bounds, so do not reopen it.
- **Document Properties dialog shows file metadata** (state, confidence 0.90, support 1): Document Properties has tabs General, Additional Metadata, Security, Initial View, Fonts, JavaScript, Custom and Advanced, reading values for invoice.pdf; Close returns to the main window.
- **Open Document Properties via File menu** (procedure, confidence 0.90, support 1): Click the File button, then click the Properties label to open the Document Properties window with its tabs.
- **Ctrl+F does not open a find bar** (warning, confidence 0.90, support 1): Pressing Ctrl+F in the invoice viewer shows no visible change or find text field; use the Search button or Advanced Search instead.
- **Search finds the word Total in invoice.pdf** (fact, confidence 0.90, support 1): Advanced Search with 'Total' typed in 'Word or phrase' and Search pressed reports '1 Text Occurrences' and shows the match '(P1) Total: 480 EUR'.
- **Page Number field does not navigate pages** (warning, confidence 0.85, support 1): Typing 2 into Page Number and pressing Return leaves the view unchanged (cursor stays at (0.00, -11.72) and counter reads 'of 3'); page 2 was never confirmed this way.
- **Switch page layout via Layout menu** (procedure, confidence 0.85, support 1): Click the 'Layout' button to open its menu, then choose 'Single Continuous' to make the pages display continuously. The chosen layout is kept.
- **invoice.pdf has no security and one font** (fact, confidence 0.85, support 1): Document Properties Security tab shows 'No security' with no open password; Fonts tab lists one font, Qoppa-HV (Standard Font), Type1, built-in encoding.
- **Zoom To field sets zoom on Return** (ui_pattern, confidence 0.80, support 1): Typing a value such as '150' into the Zoom To text field and pressing Return sets the zoom; the field then reads '150%'.
- **invoice.pdf has three pages with Helvetica font** (fact, confidence 0.80, support 1): invoice.pdf has 3 pages, page size 8.26 x 11.69 in, no security, and one font Helvetica (Type1, built-in encoding) shown in the Fonts tab.
- **Zoom To accepts typed percentage and shows it** (fact, confidence 0.80, support 1): Typing '150' into the Zoom To field and pressing Return makes the field read '150%'; the zoom readout then shows 150%.
- **Right button opens Qoppa news window** (warning, confidence 0.80, support 1): Clicking the Right button opened a Qoppa Software News dialog with a Don't show again checkbox and OK button instead of rotating the page; rotation was not confirmed.
- **Find bar Previous and Next buttons** (state, confidence 0.70, support 1): Ctrl+F opens a find bar with Previous Occurrence and Next Occurrence buttons. Escape often fails to remove them, so the bar's state is unreliable afterward.
- **Right and Left rotate buttons show no effect** (warning, confidence 0.70, support 1): Clicking the 'Right' and 'Left' push buttons repeatedly did not visibly rotate the page in the accessibility tree or the drawn view. Do not rely on them for rotation.
- **Layout button opens a view-mode menu** (ui_pattern, confidence 0.70, support 1): The Layout push button opens a menu offering Single, Single Continuous, Facing, Facing Continuous, Cover, and Cover Continuous. Selecting one does not show a confirmed layout change in the tree.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| cataloger | claude-haiku-5-5 | 45 | 170235 | 16840 | 0.02544 |
| memory_consolidator | claude-haiku-5-5 | 11 | 86267 | 10143 | 0.01370 |
| orchestrator | claude-haiku-5-5 | 5 | 30534 | 3309 | 0.00471 |
| l0_promoter | claude-haiku-5-5 | 2 | 2291 | 241 | 0.00035 |
| task_explorer | claude-haiku-5-5 | 224 | 784512 | 121230 | 0.15468 |
| task_codegen | claude-haiku-5-5 | 91 | 341063 | 232913 | 0.17755 |
| task_planner | claude-haiku-5-5 | 1 | 1197 | 444 | 0.00034 |
| page_writer | claude-haiku-5-5 | 10 | 59973 | 6425 | 0.00921 |

## Generated test results

- test_pdf_studio_viewer_search_text_1: passed
- test_pdf_studio_viewer_read_page_size_1: passed
- test_pdf_studio_viewer_read_document_properties_1: passed
- test_pdf_studio_viewer_set_page_layout_1: passed
- test_pdf_studio_viewer_set_zoom_1: passed
- test_pdf_studio_viewer_read_document_properties_1: passed
- test_pdf_studio_viewer_rotate_right_1: passed
- test_pdf_studio_viewer_go_to_page_1: passed
- test_pdf_studio_viewer_set_page_layout_2: passed
