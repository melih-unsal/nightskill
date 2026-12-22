# nightskill report: Sweet Home 3D

- Run: `sweethome3d-12221240-25ed`  
- Generated: 2026-12-22T12:53:44+00:00  
- Run cost: $2.9263 (the learning run $2.34 in 133 minutes, then two repair runs for the tools that failed)  
- App graph: 371 screens, 1001 actions tried, 1 dangerous actions avoided  
- Not explored yet: 0 menus, tabs and buttons

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `sweethome3d_save_home_as` | name: string | Saves the home under a new file name. Returns the window title showing the saved name. |
| `sweethome3d_add_furniture` | keyword: string, piece: string, price: number, x_cm: number, y_cm: number, angle: number | Adds a catalog piece to the home by its name and sets its price, X and Y position (cm) and angle in one call. Returns the furniture table rows with the new piece. |
| `sweethome3d_read_preferences` | - | Reads every setting of 'Preferences' without changing it. |
| `sweethome3d_read_modify_furniture` | item: string | Reads every setting of a row without changing it. |
| `sweethome3d_read_modify_compass` | - | Reads the window 'Modify compass' and its fields, without changing anything. |
| `sweethome3d_sort_furniture_by` | sort_by: string | Sorts the furniture list by a chosen column. Returns the furniture table rows in the new order. |
| `sweethome3d_zoom_plan_in` | - | Zooms the plan view in. Returns the visible text of the window. |
| `sweethome3d_zoom_plan_out` | - | Zooms the plan view out. Returns the visible text of the window. |
| `sweethome3d_set_view_mode` | mode: string | Switches the 3D view to aerial view or virtual visit. Returns the state of the chosen mode item. |
| `sweethome3d_set_modify_furniture` | name: string, description: string, price: number, x_cm: number, y_cm: number, elevation_cm: number, angle: number, width_cm: number, depth_cm: number, height_cm: number, item: string | Changes any settings of 'Coffee table' in one call: Name, Description, Price, X (cm), Y (cm), Elevation (cm), Angle (°), Width (cm) and 2 more. Give only what should change. sweethome3d_read_modify_furniture shows them all. |
| `sweethome3d_set_preferences` | language: string, unit: string, currency: string, new_walls_thickness: number, new_walls_height: number | Changes application preferences: language, unit, currency, new wall thickness and height. Returns the preference fields read before confirming. |
| `sweethome3d_paste_furniture` | item: string | Pastes the clipboard furniture into the home by selecting a furniture row, copying it and pasting it. Returns the furniture table rows with the new piece. |
| `sweethome3d_new_folder_in_open` | folder_name: string | Opens the Open dialog and creates a new folder, then cancels. Returns the new folder name in the file name field. |
| `sweethome3d_list_furniture` | - | Lists the furniture of the home with names, prices and X, Y positions. Returns the furniture table rows as JSON records. |
| `sweethome3d_sort_furniture` | - | Sorts the furniture list by name through the Furniture menu. Returns the furniture table rows in the new order. |
| `sweethome3d_redo_reset_elevation` | item: string | Resets the elevation of a piece, undoes it and redoes it. Returns the furniture rows. |
| `sweethome3d_set_angle` | item: string, angle_deg: number | Sets the angle in degrees of a furniture piece by its row name. Returns the angle shown for it. |
| `sweethome3d_add_catalog_piece` | keyword: string | Adds a catalog piece to the home, found by search text. Returns the furniture rows. |
| `sweethome3d_save_compressed` | - | Saves the open home to its file in compressed form. Returns the window title, which loses its unsaved marker. |
| `sweethome3d_search_catalog` | search_text: string | Searches the furniture catalog for a keyword and lists the matching catalog pieces. Returns the names of the matching catalog items; pass one as `piece` to sweethome3d_add_furniture. |

Marked destructive (`destructiveHint`, so MCP clients ask before running them):

- `sweethome3d_redo_reset_elevation`: clicks menu item 'Reset elevation'

## Skipped or failed

- `sweethome3d_delete_furniture`: its test passes name='Armchair', but no table row with that name was seen, so the click finds nothing: use one the screens show, e.g. ['Armchair 87', 'Armchair 200', 'Armchair 120', 'Armchair 36.8']

Dangerous actions seen and avoided:

- File > Exit quits the app, which the user rules forbid

## End-to-end test with Claude Code

Status: **passed**. Task: Use the nightskill-sweethome3d MCP tools to do this: Reads every setting of 'Preferences' without changing it. Arguments: {}. Reply with the result only.
Expected `"Language": "English"`, answer: '```json\n{"Language": "English", "Unit": "Centimeter", "Currency": "EUR €", "Use sales tax": false, "Visible": true, "Enabled": false, "Default font": "System default", "Icon size": "128×128", "New walls thickness": "7.6", "New walls height": "243.8", "New levels floor thickness": "12", "Check update'

## What was learned (confidence >= threshold)

- **Add a catalog piece to the home** (procedure, confidence 0.99, support 7): Type a keyword into Search:, select the matching list item in the catalog, then click push button 'Add catalog selected furniture to home'; the row appears in the furniture table.
- **Save the current home under a new name** (procedure, confidence 0.99, support 6): Click menu File, choose Save as..., type the name into File Name:, then click push button Save; the window title changes to the new file name.
- **Ctrl+Shift+S opens a Save dialog unexpectedly** (warning, confidence 0.86, support 4): Ctrl+Shift+S opens the Save dialog for flat.sh3d; pressing Cancel returns to the home without saving the file.
- **Edit a furniture piece's position via Modify furniture** (procedure, confidence 0.94, support 3): Select the furniture table row, press ctrl+e to open Modify furniture, type into spin button X (cm) or Elevation (cm), then click OK to apply the change.
- **Create photo dialog sets render options** (state, confidence 0.89, support 3): Create photo has Width and Height pixel fields, Apply proportions, an aspect ratio combo (3D view, Square, 4:3, 3:2, 16:9, 2:1, 2.40:1), Quality slider, Date and Time, Lens and Renderer. Create renders the image; Close dismisses it.
- **Cut a furniture piece then undo it** (procedure, confidence 0.97, support 2): Select the 'Coffee table €79.00' table row, click push button 'Cut'; the row disappears at once and Total price drops from €278.00 to €199.00. Click push button 'Undo Cut' to restore it and the total to €278.00.
- **Open the Create photo dialog from 3D view menu** (procedure, confidence 0.92, support 2): Click menu '3D view', then click menu item 'Create photo...'. The toolbar button 'Create a photo from 3D view' opens the same dialog.
- **Export plan to SVG from Plan menu** (fact, confidence 0.87, support 2): Plan > Export to SVG format... opens a Save dialog with Save In, File Name prefilled as flat.svg and Files of Type set to SVG. Save writes the file; Cancel leaves.
- **Store point of view dialog takes a name** (state, confidence 0.82, support 2): 3D view menu item 'Store point of view...' opens a dialog with a name field, OK and Cancel; OK stores the named view.
- **Open a saved home through File menu** (procedure, confidence 0.90, support 1): Click menu File, then menu item Open..., type the file name into File Name:, choose Files of Type if needed, then click push button Open.
- **Exit quits the whole application** (warning, confidence 0.90, support 1): File > Exit quits the entire Sweet Home 3D application, not just the current home window, so it should be avoided during exploration.
- **Cut removes furniture without confirmation** (fact, confidence 0.90, support 1): Cut removes the selected furniture piece immediately with no confirmation dialog, and the toolbar then shows 'Undo Cut' and 'Paste' buttons.
- **Add catalog furniture by searching and selecting** (procedure, confidence 0.90, support 1): Type a query into Search: to filter the catalog, click the matching list item, then click 'Add catalog selected furniture to home'; a table row for the piece appears.
- **Change furniture price via Modify furniture dialog** (procedure, confidence 0.90, support 1): Select the furniture row, open Modify furniture (ctrl+e), set Price in the spin button, click OK. The row price and Total price update, and an Undo Modify button appears.
- **Modify furniture OK persists height and price** (fact, confidence 0.90, support 1): After entering Height (cm) 80 and Price 250 and clicking OK, reopening Modify furniture shows the same values and the table row reads 'Bedside table €250.00' with total price rising to €528.00.
- **Furniture table row opens Modify furniture** (fact, confidence 0.90, support 1): Double-clicking a furniture row such as 'Armchair' in the home table opens the Modify furniture dialog showing its name, price, position, angle and size fields.
- **Typed dialog values apply only after OK** (ui_pattern, confidence 0.90, support 1): Spin button edits in Modify furniture only display until OK is clicked; OK then adds Undo Modify to the undo stack and marks the title with an asterisk.
- **Paste a copied furniture piece with ctrl+v** (procedure, confidence 0.85, support 1): Press ctrl+v in the main window to paste a second Coffee table row; Total price rises from €278.00 to €357.00 and Undo Paste appears.
- **Modify furniture dialog holds typed values until OK** (state, confidence 0.85, support 1): Modify furniture keeps typed Price, Height, Elevation and Angle values as pending edits that apply only after OK; Escape discards them.
- **Set furniture X and Y position via dialog** (procedure, confidence 0.85, support 1): Double-click the furniture table row to open Modify furniture, type values into spin buttons X (cm) and Y (cm), then click OK; the window title gains an asterisk and Undo Modify appears.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| orchestrator | claude-haiku-5-5 | 1 | 4999 | 912 | 0.00096 |
| explorer | claude-haiku-5-5 | 46 | 213784 | 17170 | 0.03268 |
| codegen | claude-sonnet-5-5 | 3 | 105021 | 2551 | 0.24067 |
| page_writer | claude-haiku-5-5 | 6 | 38386 | 4017 | 0.00585 |
| memory_consolidator | claude-haiku-5-5 | 3 | 27087 | 3084 | 0.00425 |
| l0_promoter | claude-haiku-5-5 | 1 | 1433 | 9 | 0.00015 |

## Generated test results

- test_sweethome3d_read_preferences_1: passed
- test_sweethome3d_read_modify_furniture_1: passed
- test_sweethome3d_read_modify_compass_1: passed
- test_sweethome3d_sort_furniture_by_1: passed
- test_sweethome3d_zoom_plan_in_1: passed
- test_sweethome3d_zoom_plan_out_1: passed
- test_sweethome3d_list_furniture_1: passed
- test_sweethome3d_sort_furniture_1: passed
- test_sweethome3d_search_catalog_1: passed
- test_sweethome3d_add_furniture_1: passed
- test_sweethome3d_save_home_as_1: passed
- test_sweethome3d_set_view_mode_1: passed
- test_sweethome3d_set_modify_furniture_1: passed
- test_sweethome3d_set_preferences_1: passed
- test_sweethome3d_paste_furniture_1: passed
- test_sweethome3d_new_folder_in_open_1: passed
- test_sweethome3d_redo_reset_elevation_1: passed
- test_sweethome3d_set_angle_1: passed
- test_sweethome3d_add_catalog_piece_1: passed
- test_sweethome3d_save_compressed_1: passed
