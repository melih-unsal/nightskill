# nightskill report: GNU Image Manipulation Program

- Run: `gimp-2-10-12201158-2928`  
- Generated: 2026-12-20T12:37:38+00:00  
- Run cost: $0.8873 (budget $3.00)  
- App graph: 141 screens, 340 actions tried, 4 dangerous actions avoided  
- Not explored yet: 86 menus, tabs and buttons (menu item 'Manage Saved Presets...', menu item 'Document History', menu item 'From Clipboard', menu item 'Screenshot...', menu item 'nightskill-export-test.png' and 81 more)

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `gimp_2_10_open_image` | file_path: string | Opens an image file from its full path in a new image window. Returns the window title with the image size. |
| `gimp_2_10_new_image` | - | Creates a blank image with the default 1920x1080 size. Returns the window title with the image size. |
| `gimp_2_10_scale_image` | width: integer, height: integer | Scales the open image to a new width and height in pixels. Returns the window title with the new size. |
| `gimp_2_10_rotate_image` | - | Rotates the open image 90 degrees clockwise. Returns the window title with the swapped size. |
| `gimp_2_10_adjust_brightness` | brightness: integer | Changes the brightness of the open image via Colors > Brightness-Contrast. Returns the window title, which gains an asterisk. |
| `gimp_2_10_add_layer` | layer_name: string, opacity: number | Adds a new layer with a given name and opacity to the open image. Returns the window title, which shows the new layer count. |
| `gimp_2_10_duplicate_layer` | - | Duplicates the active layer into a new layer above it. Returns the layer names in stack order. |
| `gimp_2_10_delete_layer` | - | Deletes the active layer of the open image. Returns the window title with the layer count after deletion. |
| `gimp_2_10_undo` | - | Undoes the last change to the open image. Returns the window title after the undo. |
| `gimp_2_10_new_image_zoom_fit` | - | Creates a blank image and turns on zoom-to-fit so the image fits the window. Returns the window title with the image size. |
| `gimp_2_10_duplicate_image` | - | Makes a copy of the open image as a new untitled image window, leaving the original untouched. Returns the window title of the new image. |
| `gimp_2_10_new_image_from_visible` | - | Creates a new single-layer image from the visible layers without changing the original. Returns the window title. |
| `gimp_2_10_save_to_channel` | - | Saves the current selection of the open image as a channel for later reuse. Returns the window title of the image. |
| `gimp_2_10_fit_canvas_to_layers` | - | Resizes the canvas of the open image to fit its layers exactly. Returns the window title with the image size. |
| `gimp_2_10_set_canvas_size` | width: integer, height: integer, x_offset: integer, y_offset: integer, fill: string | Changes the canvas width, height and offset of the open image and chooses how the new area is filled. Returns the window title with the new size. |
| `gimp_2_10_lock_layer_pixels` | - | Turns the pixel lock of the active layer on or off. Returns whether the lock is on. |
| `gimp_2_10_lock_layer_position` | - | Turns the position and size lock of the active layer on. Returns whether the lock is on. |
| `gimp_2_10_choose_text_color` | html_notation: string | Sets the text tool color from an HTML notation value such as ff0000 in the Text Color dialog. Returns the HTML notation shown in the dialog before it is confirmed. |
| `gimp_2_10_new_custom_image` | width: integer, height: integer | Creates a new blank image of a chosen width and height in pixels. Returns the image window title, which shows the new size. |
| `gimp_2_10_adjust_hue_saturation` | lightness: number | Changes the lightness of the open image through Colors > Hue-Saturation. Returns the window title, which gains an asterisk. |
| `gimp_2_10_flip_horizontal` | - | Flips the open image horizontally via Image > Transform. Returns the window title, which gains an asterisk. |
| `gimp_2_10_flip_vertical` | - | Flips the open image vertically via Image > Transform. Returns the window title, which gains an asterisk. |
| `gimp_2_10_rotate_180` | - | Rotates the open image 180 degrees via Image > Transform. Returns the window title, which gains an asterisk. |
| `gimp_2_10_crop_to_content` | - | Crops the open image to its content via Image > Crop to Content. Returns the window title with the image size. |
| `gimp_2_10_flatten_image` | - | Flattens all layers of the open image into one layer via Image > Flatten Image. Returns the window title with the layer count. |
| `gimp_2_10_add_layer_group` | - | Adds a new layer group to the open image and returns the image window title, which shows the new layer count. |
| `gimp_2_10_convert_grayscale` | - | Converts the open image to Grayscale mode. Returns the image window title, which shows the Grayscale mode. |
| `gimp_2_10_export_image` | file_path: string | Exports the open image to a file; the extension sets the format. Returns the image window title, which shows (exported). |
| `gimp_2_10_lower_layer` | - | Moves the active layer one step down in the layer stack. Returns the layer names in stack order. |
| `gimp_2_10_raise_layer` | - | Moves the active layer one step up in the layer stack. Returns the layer names in stack order. |
| `gimp_2_10_merge_down` | - | Merges the active layer into the visible layer below it. Returns the window title with the layer count. |
| `gimp_2_10_revert_image` | - | Reverts the open image to its saved state, discarding unsaved edits. Returns the window title afterwards. |

Marked destructive (`destructiveHint`, so MCP clients ask before running them):

- `gimp_2_10_delete_layer`: clicks menu item 'Delete Layer'

## Skipped or failed

Nothing was skipped.

Dangerous actions seen and avoided:

- Quit closes the application
- Send by Email sends content outside the sandbox
- Read Online opens an external browser page outside the sandbox
- Reset all Filters resets every filter's default settings for the app

## End-to-end test with Claude Code

Not run: no verified tool. Run `nightskill test gimp-2-10 --e2e` where Claude Code is installed.

## What was learned (confidence >= threshold)

- **Add a layer via New Layer dialog** (procedure, confidence 0.92, support 2): Click push button 'Create a new layer and add it to the image', then click OK in the New Layer dialog; the Layers dock gains a new layer above Background.
- **Create a New Image dialog for new documents** (state, confidence 0.90, support 1): The 'Create a New Image' dialog sets Template, Width and Height with an OK button that creates the image and Cancel to abort.
- **Open sample photo by typing its path in Open Image** (procedure, confidence 0.90, support 1): To open a file, choose File > Open..., type the full path into the Location field of the Open Image dialog, and press Return. The image window then shows the photo.
- **Rotate open image 90 degrees clockwise** (procedure, confidence 0.90, support 1): With the image window focused, open Image > Transform and click Rotate 90° clockwise; canvas swaps width and height and the title gains an asterisk.
- **Scale image width via Image Scale Image** (procedure, confidence 0.90, support 1): Click menu Image, click menu item Scale Image..., type the width into spin button Width, click push button Scale; the window title then shows the new size, e.g. 960x540.
- **Convert image to Grayscale and revert with undo** (procedure, confidence 0.90, support 1): Image > Mode > Grayscale converts the image; title changes to Grayscale 8-bit. Ctrl+Z reverts the mode change back to RGB color 8-bit.
- **Create a blank 1920x1080 image via File New** (procedure, confidence 0.90, support 1): Click menu 'File', click menu item 'New...', confirm spin buttons Width 1920 and Height 1080 in Create a New Image, then click push button 'OK' to open a blank untitled image.
- **Image menu contents and Transform submenu** (fact, confidence 0.90, support 1): The Image menu lists Duplicate, Mode, Precision, Color Management, Transform, Canvas Size, Scale Image and Crop to Content; Transform offers flips, 90/180 rotations and Arbitrary Rotation.
- **Open photo.png by typed path via File Open** (procedure, confidence 0.90, support 1): Click File > Open..., type the full path into the Location field of the Open Image dialog, then press Return to load the image as a new window.
- **Deleting the only layer empties the image** (warning, confidence 0.90, support 1): Delete this layer on the single remaining layer leaves the image with 0 layers. Duplicate first, delete only the copy, or press ctrl+z to restore.
- **Adjust brightness via Colors Brightness-Contrast dialog** (procedure, confidence 0.90, support 1): Open Colors > Brightness-Contrast..., type a value such as 20 into the Brightness spin button, press Tab, then click OK to apply. Layer size grows and title gains '*'.
- **Image Recovery prompt offers Recover or Discard** (ui_pattern, confidence 0.90, support 1): On startup a crash-recovery Image Recovery dialog offers Recover (reopens the session as Untitled) or Discard (starts clean without restoring files).
- **Colors dialogs apply only on OK, Cancel discards** (ui_pattern, confidence 0.90, support 1): In Colors dialogs such as Brightness-Contrast and Levels, edits are applied to the image only when OK is pressed; Cancel discards the change without applying it.
- **Do not export over the person's photo.png** (warning, confidence 0.90, support 1): Exporting under the name photo.png in its own folder would overwrite the person's sample file. Use a new name such as nightskill-export-test.png instead.
- **File menu contents of the GIMP main window** (fact, confidence 0.90, support 1): The File menu contains New..., Create, Open..., Open as Layers..., Open Location..., Open Recent and Quit.
- **Duplicate a layer then merge it back down** (procedure, confidence 0.90, support 1): Click 'Create a duplicate of the layer and add it to the image' to add 'photo.png copy', then Layer > Merge Down to merge it into photo.png, leaving one layer.
- **Send by Email and Quit must never be used** (warning, confidence 0.90, support 1): File menu items 'Send by Email...' and 'Quit' leave the sandbox or end the session. Avoid them; 'Print...' is also excluded by the objective.
- **Exported image window confirms the export** (state, confidence 0.85, support 1): After a successful export the image window is titled '[nightskill-export-test] (exported)' and its status text reads Image exported to the chosen path, showing the export succeeded.
- **Ctrl+Z reverts the last change** (ui_pattern, confidence 0.85, support 1): Pressing ctrl+z in an image window undoes the most recent edit, such as a layer deletion, restoring the prior state.
- **Create blank image and add a layer** (procedure, confidence 0.85, support 1): File > New, then OK creates a blank image. Layer > New Layer... opens the New Layer dialog; OK adds a layer shown in the Layers panel.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| cataloger | claude-haiku-5-5 | 15 | 65380 | 7791 | 0.01043 |
| memory_consolidator | claude-haiku-5-5 | 16 | 164603 | 14320 | 0.02362 |
| orchestrator | claude-haiku-5-5 | 8 | 71760 | 4863 | 0.00961 |
| home_reader | claude-haiku-5-5 | 1 | 3917 | 425 | 0.00060 |
| explorer | claude-haiku-5-5 | 229 | 1015784 | 76243 | 0.15270 |
| codegen | claude-sonnet-5-5 | 19 | 211029 | 18610 | 0.68705 |
| researcher | claude-haiku-5-5 | 2 | 19804 | 2514 | 0.00324 |

## Generated test results

No tests ran.
