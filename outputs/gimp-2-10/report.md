# nightskill report: GNU Image Manipulation Program

- Run: `gimp-2-10-12210053-4c10`  
- Generated: 2026-12-21T03:50:52+00:00  
- Run cost: $2.9409 (budget $6.00)  
- App graph: 1005 screens, 2010 actions tried, 5 dangerous actions avoided  
- Not explored yet: 0 menus, tabs and buttons

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `gimp_2_10_scale_image` | width: integer, height: integer | Scales the entire open image to a given width and height. Returns the window title with the new size. |
| `gimp_2_10_duplicate_layer` | - | Duplicates the active layer of the open image. Returns the window title showing the layer count. |
| `gimp_2_10_merge_down` | - | Merges the active layer down into the layer below. Returns the window title with the layer count. |
| `gimp_2_10_open_image` | path: string | Opens an image file in GIMP from its full path. Returns the window title showing the image size and layer count. |
| `gimp_2_10_crop_to_content` | - | Crops the open image to its content. Returns the window title with the new image size. |
| `gimp_2_10_new_image` | width: integer, height: integer | Creates a blank image of the given width and height in pixels. Returns the visible text after the image is created. |
| `gimp_2_10_open_as_layers` | path: string | Opens an image file as a new layer in the current image, from its full path. Returns the window title with the layer count. |
| `gimp_2_10_add_layer` | layer_name: string | Adds a new empty layer with the given name on top of the open image. Returns the window title, which shows the new layer count. |
| `gimp_2_10_save_image` | name: string | Saves the open image as an XCF file with the given name in the current folder. Returns the window title after saving. |
| `gimp_2_10_save_as` | name: string | Saves the open image under a new file name. Returns the window title after saving. |
| `gimp_2_10_scale_image_interp` | width: integer, height: integer, interpolation: string | Scales the whole image to new pixel dimensions with a chosen interpolation. Returns the window title with the new size. |
| `gimp_2_10_color_to_alpha` | transparency_threshold: number, opacity_threshold: number | Turns a color of the active layer into transparency using transparency and opacity thresholds. Returns the visible text after applying. |
| `gimp_2_10_adjust_hue_chroma` | hue: number, chroma: number, lightness: number | Shifts the hue, chroma and lightness of the active layer of the open image. Returns the visible text after the change is applied. |
| `gimp_2_10_adjust_hue_saturation` | color_range: string, hue: number, saturation: number, lightness: number | Changes hue, lightness and saturation of the active layer, for the whole image or one color range. Returns the visible text after applying. |
| `gimp_2_10_change_saturation` | scale: number | Makes the colors of the active layer more or less vivid. Returns the visible text after applying. |
| `gimp_2_10_adjust_exposure` | black_level: number, exposure: number | Brightens or darkens the active layer by stops and sets the black level. Returns the visible text after applying. |
| `gimp_2_10_shadows_highlights` | shadows_exposure: number, shadows_saturation: number, highlights_exposure: number, highlights_saturation: number | Recovers shadows and highlights of the active layer. Returns the visible text after applying. |
| `gimp_2_10_adjust_brightness_contrast` | brightness: number, contrast: number | Changes brightness and contrast of the active layer. Returns the visible text after applying. |
| `gimp_2_10_adjust_levels` | channel: string, low_input: number, gamma: number, high_input: number, low_output: number, high_output: number | Adjusts the levels (black point, gamma, white point, output range) of one channel of the open image. Returns the visible text after applying. |
| `gimp_2_10_colorize` | hue: number, saturation: number, lightness: number | Tints the open image with a hue, saturation and lightness. Returns the visible text afterwards. |
| `gimp_2_10_posterize` | levels: integer | Reduces the open image to a number of tonal levels. Returns the visible text afterwards. |
| `gimp_2_10_dither` | red_levels: integer, green_levels: integer, blue_levels: integer, alpha_levels: integer, matrix: string | Reduces color levels per channel of the open image with dithering. Returns the visible text afterwards. |
| `gimp_2_10_gaussian_blur` | std_dev_x: number, std_dev_y: number | Applies a Gaussian blur to the active layer of the open image. Returns the window title after the filter is applied. |
| `gimp_2_10_mean_curvature_blur` | iterations: integer | Applies a mean curvature blur to the active layer, smoothing while preserving edges. Returns the window title after applying. |
| `gimp_2_10_pixelize` | block_width: integer, block_height: integer | Pixelizes the active layer into square blocks of a given size. Returns the window title after applying. |
| `gimp_2_10_selective_gaussian_blur` | radius: number, max_delta: number | Blurs the active layer while preserving edges, using a radius and a maximum colour delta. Returns the visible text after applying. |
| `gimp_2_10_circular_motion_blur` | rotation_angle: number | Blurs the active layer in a circular arc around a centre point. Returns the visible text after applying. |
| `gimp_2_10_linear_motion_blur` | length: number, angle: number | Blurs the active layer in a straight direction to simulate movement. Returns the visible text after applying. |
| `gimp_2_10_zoom_motion_blur` | - | Blurs the active layer radially toward a centre point like a zoom shot. Returns the visible text after applying. |
| `gimp_2_10_deinterlace` | field: string, direction: string, block_size: integer | Removes interlacing artifacts from the active layer by interpolating one field. Returns the visible text after applying. |
| `gimp_2_10_high_pass` | standard_deviation: number, contrast: number | Sharpens fine detail of the active layer with a high-pass filter. Returns the visible text after applying. |
| `gimp_2_10_reduce_noise` | iterations: integer | Reduces noise in the active layer. Returns the visible text after applying. |
| `gimp_2_10_remove_red_eye` | red_eye_threshold: number | Removes red eye from the active layer or selection. Returns the visible text after applying. |
| `gimp_2_10_smooth_keep_edges` | radius: integer, pairs: integer | Smooths the active layer while preserving edges with Symmetric Nearest Neighbor. Returns the visible text after applying. |
| `gimp_2_10_unsharp_mask` | standard_deviation: number, scaling_factor: number | Sharpens the active layer with an unsharp mask. Returns the visible text after applying. |
| `gimp_2_10_destripe` | width: integer | Removes vertical streaks from the active layer with the Destripe filter. Returns the window title after applying. |
| `gimp_2_10_nl_filter` | method: string, radius: number, alpha: number | Reduces noise on the active layer with the NL Filter. Returns the window title after applying. |
| `gimp_2_10_wavelet_decompose` | scales: integer | Splits the image into wavelet scale layers. Returns the window title with the layer count. |
| `gimp_2_10_apply_lens` | refraction_index: number | Applies the Apply Lens distortion to the active layer. Returns the window title after applying. |
| `gimp_2_10_apply_engrave` | resolution: integer | Gives the active layer an engraved line-art look with a chosen line resolution. Returns the window title after applying. |
| `gimp_2_10_apply_lens_distortion` | second_order_distortion: number, fourth_order_distortion: number | Corrects barrel or pincushion lens distortion on the active layer. Returns the window title after applying. |
| `gimp_2_10_apply_kaleidoscope` | mirror_count: integer, mirror_rotation: number | Mirrors the active layer into a symmetric kaleidoscope pattern. Returns the window title after applying. |
| `gimp_2_10_apply_mosaic` | tile_type: string, tile_size: number | Turns the active layer into a mosaic of tiles of a chosen shape and size. Returns the window title after applying. |
| `gimp_2_10_apply_newsprint` | pattern: string, pattern_size: number | Renders the active layer as a halftone newsprint effect. Returns the window title after applying. |
| `gimp_2_10_apply_shift` | direction: string | Shifts the active layer's pixels randomly along a direction for a jittered look. Returns the visible text after the filter is applied. |
| `gimp_2_10_apply_spherize` | mode: string | Bulges the active layer into a sphere-like shape with the Spherize filter. Returns the visible text after the filter is applied. |
| `gimp_2_10_value_propagate` | propagate_direction: string | Propagates bright or dark values across the active layer with the Value Propagate filter. Returns the visible text after the filter is applied. |
| `gimp_2_10_apply_waves` | amplitude: number, period: number | Applies a wave distortion to the active layer with a chosen amplitude and period. Returns the visible text after the filter is applied. |
| `gimp_2_10_slur` | amount: string | Applies the Slur noise filter to the active layer with a given amount. Returns the visible text after applying. |
| `gimp_2_10_spread` | horizontal_spread: integer, vertical_spread: integer | Spreads the layer's pixels randomly within horizontal and vertical radii. Returns the visible text after applying. |
| `gimp_2_10_neon` | radius: string, strength: string | Adds a neon glow edge effect to the layer. Returns the visible text after applying. |
| `gimp_2_10_image_gradient` | output: string | Visualizes the gradient magnitude or direction of the active layer with the Image Gradient filter. Returns the window title after it is applied. |
| `gimp_2_10_gegl_graph` | - | Applies the GEGL graph filter with its default graph to the active layer. Returns the window title after it is applied. |
| `gimp_2_10_cubism` | tile_size: number, tile_expansion: number | Applies the Cubism filter to the active layer with tile size and expansion. Returns the visible text after applying. |
| `gimp_2_10_glass_tile` | tile_width: integer | Applies the Glass Tile filter to the active layer. Returns the visible text after applying. |
| `gimp_2_10_filmstrip` | height: integer, start_index: integer | Combines open images into a filmstrip image with height and start index. Returns the window title. |
| `gimp_2_10_lens_blur` | blur_radius: number, highlight_strength: number | Applies a Lens Blur to the active layer with a blur radius and highlight strength. Returns the window title after applying. |
| `gimp_2_10_median_blur` | shape: string, neighborhood_radius: integer | Applies a Median Blur to the active layer to reduce noise while keeping edges. Returns the window title after applying. |
| `gimp_2_10_superpixel_clusters` | region_size: integer, cluster_size: integer, iterations: integer | Segments the active layer into superpixel clusters with Simple Linear Iterative Clustering. Returns the visible text after applying. |
| `gimp_2_10_softglow` | glow_radius: number, brightness: number, sharpness: number | Adds a soft glow to the active layer with the Softglow filter. Returns the visible text after applying. |
| `gimp_2_10_waterpixels` | superpixel_size: integer, regularity: number, color_mode: string | Splits the active layer into superpixel regions with the Waterpixels filter. Returns the visible text after applying. |
| `gimp_2_10_whirl_pinch` | whirl_angle: number, pinch_amount: number, radius: number | Applies the Whirl and Pinch distort filter to the open image's layer with the given angle, pinch and radius. Returns the window title, which gains an asterisk once the image is modified. |
| `gimp_2_10_wind_effect` | style: string, direction: string, edge_mode: string, threshold: number, strength: number | Applies the Wind filter to the open image's layer with the chosen style, direction and edge. Returns the window title, which gains an asterisk once the image is modified. |
| `gimp_2_10_emboss_legacy` | mode: string, depth: number, elevation: number, azimuth: number | Applies the legacy Emboss filter to the open image's layer in bumpmap or emboss mode. Returns the window title, which gains an asterisk once the image is modified. |
| `gimp_2_10_bloom` | glow_strength: number, glow_radius: number, threshold: number, softness: number | Adds a soft glow to the bright areas of the open image's layer using the Bloom filter. Returns the window title, which gains an asterisk once the image is modified. |
| `gimp_2_10_drop_shadow` | path: string | Opens an image file from a full path in a new GIMP window so other tools can act on it. Returns the window title with the image size. |
| `gimp_2_10_convolution_matrix` | center_value: string | Applies the Convolution Matrix filter to the open image, setting the centre weight of the 5x5 kernel (the other weights stay 0). Returns the window title after applying. |
| `gimp_2_10_normal_map` | height_scale: string | Creates a normal map from the image brightness with a height scale. Returns the window title after applying. |
| `gimp_2_10_apply_canvas` | light_direction: string | Gives the image a canvas texture with a chosen light direction. Returns the window title after applying. |
| `gimp_2_10_photocopy_legacy` | percent_white: number, percent_black: number, sharpness: number, mask_radius: number | Applies the legacy Photocopy filter to the open image so it looks like a black-and-white photocopy. Returns the window title of the image after the filter, which shows the unsaved-change asterisk. |
| `gimp_2_10_add_layer_mask` | mask_type: string | Adds a layer mask of the chosen initial type to the active layer of the open image. Returns the window title after the mask is added. |
| `gimp_2_10_flatten_image` | - | Flattens all layers of the open image into a single layer. Returns the window title with the layer count. |
| `gimp_2_10_new_layer_from_visible` | - | Creates a new layer from the visible image content. Returns the window title with the layer count. |
| `gimp_2_10_delete_layer` | - | Deletes the active layer of the open image. Returns the window title with the layer count. |
| `gimp_2_10_zealous_crop` | - | Crops away borders of uniform colour from the open image with Zealous Crop. Returns the window title with the new image size. |
| `gimp_2_10_open_image_file` | file_name: string | Opens an existing image file from disk by its full path in a new GIMP window. Returns the window title showing the image size and layer count. |
| `gimp_2_10_color_balance` | range: string, yellow_blue: number, magenta_green: number, cyan_red: number | Shifts shadows, midtones or highlights of the active layer toward cyan-red, magenta-green or yellow-blue. Returns the visible text after applying. |
| `gimp_2_10_distort_selection` | smooth: integer, granularity: integer, spread: integer, threshold: integer | Applies the Script-Fu Select > Distort effect to the open image with the given smoothing, granularity, spread and threshold. Returns the window title, which gains an asterisk once the image is modified. |
| `gimp_2_10_round_corners` | radius_percent: integer | Applies the Script-Fu Select > Rounded Rectangle effect to the open image with the given radius percentage. Returns the window title, which gains an asterisk once the image is modified. |
| `gimp_2_10_canvas_size` | width: integer, height: integer, x_offset: integer, y_offset: integer | Changes the canvas size of the open image without scaling its content, with an optional offset of the content. Returns the window title showing the new size. |
| `gimp_2_10_merge_visible` | merge_type: string | Merges all visible layers of the open image into one layer, choosing how the result is sized. Returns the window title showing the layer count. |
| `gimp_2_10_border_average` | thickness: string | Computes the average colour along the border of the open image with a chosen border thickness. Returns the visible text after the dialog is confirmed. |
| `gimp_2_10_sepia` | strength: string | Gives the active layer a sepia tone with a chosen strength. Returns the window title after applying. |
| `gimp_2_10_export_image` | name: string | Exports the open image to a file such as PNG at a full path. Returns the window title after exporting. |
| `gimp_2_10_invert_colors` | - | Inverts the colors of the active layer of the open image. Returns the window title after applying. |
| `gimp_2_10_threshold` | - | Opens Threshold on the active layer and confirms it with defaults, turning the image to black and white. Returns the window title after applying. |
| `gimp_2_10_save_copy` | name: string | Saves a copy of the open image under a new name while keeping the current image open. Returns the status text visible after saving. |
| `gimp_2_10_create_template` | template_name: string | Saves the open image's settings as a new image template with a given name. Returns the visible text after the dialog closes. |
| `gimp_2_10_scale_layer` | width: integer, height: integer | Scales only the current layer to new pixel dimensions. Returns the window title. |
| `gimp_2_10_layer_boundary_size` | width: integer, height: integer, x_offset: integer, y_offset: integer | Resizes or moves the layer boundary without scaling content. Returns the window title. |
| `gimp_2_10_configure_grid` | style: string, vertical_spacing: number, horizontal_spacing: number | Sets the image grid line style, spacing and offsets in GIMP. Returns the window title after the grid dialog closes. |
| `gimp_2_10_adjust_curves` | channel: string | Opens the Curves dialog, picks the channel and curve type, and applies. Returns the window title. |
| `gimp_2_10_apply_ripple` | wave_type: string | Applies the Ripple distortion filter with a chosen wave type. Returns the window title. |
| `gimp_2_10_video_degradation` | - | Applies the Video Degradation filter. Returns the window title. |
| `gimp_2_10_add_supernova` | radius: integer, spokes: integer | Adds a supernova starburst to the layer with given radius and spokes. Returns the window title. |
| `gimp_2_10_add_lens_flare` | flare_center_x: number, flare_center_y: number | Adds a lens flare at given coordinates. Returns the window title. |
| `gimp_2_10_add_gradient_flare` | gradient: string | Adds a gradient flare to the open image using a chosen flare gradient. Returns the window title after applying, which gains an asterisk. |
| `gimp_2_10_apply_lighting_effects` | distance: number | Applies 3D Lighting Effects to the open image with a chosen observer distance. Returns the window title after applying. |
| `gimp_2_10_add_sparkle` | spike_points: integer, spike_length: integer, flare_intensity: number | Adds star-like sparkles to bright points of the open image. Returns the window title after applying. |
| `gimp_2_10_add_vignette` | vignette_radius: number, falloff_linearity: number | Adds a vignette to the open image with a chosen radius and falloff. Returns the window title after applying. |
| `gimp_2_10_perspective_shadow` | opacity: integer, blur_radius: integer, angle: number | Adds a perspective shadow to the open image. Returns the window title after applying. |
| `gimp_2_10_xach_effect` | drop_shadow_blur_radius: integer, drop_shadow_opacity: integer | Applies the Xach-Effect drop shadow and highlight to the open image. Returns the window title after applying. |
| `gimp_2_10_edge_detect` | algorithm: string, edge_detection_amount: string | Detects edges in the open image with the Edge filter using a chosen algorithm. Returns the window title showing the image was modified. |
| `gimp_2_10_cartoon_legacy` | percent_black: string, mask_radius: string | Applies the legacy Cartoon filter to the open image. Returns the window title of the edited image. |
| `gimp_2_10_clothify` | depth: integer, elevation: string, azimuth: string, blur_y: integer, blur_x: integer | Applies the Clothify cloth texture filter to the open image. Returns the window title of the edited image. |
| `gimp_2_10_gimpressionist` | preset: string | Repaints the open image with a GIMPressionist preset. Returns the window title of the edited image. |
| `gimp_2_10_weave` | thread_intensity: string, thread_density: string, thread_length: string, shadow_depth: string, shadow_darkness: string, ribbon_spacing: string, ribbon_width: string | Applies the Weave woven ribbon texture to the open image. Returns the window title of the edited image. |
| `gimp_2_10_focus_blur` | blur_type: string, blur_radius: number | Applies a Focus Blur to the current layer with a chosen blur shape, method and radius. Returns the window title after applying. |
| `gimp_2_10_rotate_image` | - | Rotates the open image 90 degrees clockwise. Returns the window title with the swapped size. |
| `gimp_2_10_adjust_brightness` | brightness: integer | Changes the brightness of the open image via Colors > Brightness-Contrast. Returns the window title, which gains an asterisk. |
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
| `gimp_2_10_flip_horizontal` | - | Flips the open image horizontally via Image > Transform. Returns the window title, which gains an asterisk. |
| `gimp_2_10_flip_vertical` | - | Flips the open image vertically via Image > Transform. Returns the window title, which gains an asterisk. |
| `gimp_2_10_rotate_180` | - | Rotates the open image 180 degrees via Image > Transform. Returns the window title, which gains an asterisk. |
| `gimp_2_10_add_layer_group` | - | Adds a new layer group to the open image and returns the image window title, which shows the new layer count. |
| `gimp_2_10_convert_grayscale` | - | Converts the open image to Grayscale mode. Returns the image window title, which shows the Grayscale mode. |
| `gimp_2_10_lower_layer` | - | Moves the active layer one step down in the layer stack. Returns the layer names in stack order. |
| `gimp_2_10_raise_layer` | - | Moves the active layer one step up in the layer stack. Returns the layer names in stack order. |
| `gimp_2_10_revert_image` | - | Reverts the open image to its saved state, discarding unsaved edits. Returns the window title afterwards. |

Marked destructive (`destructiveHint`, so MCP clients ask before running them):

- `gimp_2_10_remove_red_eye`: its name says it removes data (gimp_2_10_remove_red_eye)
- `gimp_2_10_drop_shadow`: its name says it removes data (gimp_2_10_drop_shadow)
- `gimp_2_10_delete_layer`: clicks menu item 'Delete Layer'

## Skipped or failed

- `gimp_2_10_crop_to_selection`: AssertionError: got '[photo] (imported)-1.0 (RGB color 8-bit gamma integer, GIMP built-in sRGB, 1 layer) 640x400 – GIMP', the same as before it acted: what it clicked changed nothing there, so that control may do something else (a toolbar 'Clear' that clears formatting); try another route, such as a (fix rejected: the exploration never saw a spin button named 'Shrink selection by'; close names it saw: ['Width of selection', 'Height of selection']. Copy names exactly from the route and the screens)
- `gimp_2_10_display_filter`: AssertionError: inconclusive: the tool read '[photo] (imported)-1.0 (RGB color 8-bit gamma integer, GIMP built-in sRGB, 1 layer) 640x400 – GIMP', the same as before it acted, so the test cannot tell whether it did anything. Use args or a setup that make its effect show (the square root of 9, not of  (fix rejected: no test case: give it one, with argument values the screens offer and the value the tool reads after it acts (a cell it wrote, a toggle's state 'checked', a field of the dialog); when it acts on data, a `setup` with another tool that writes that data first)
- `gimp_2_10_set_layer_mode_opacity`: fastmcp.exceptions.ToolError: Error calling tool 'gimp_2_10_set_layer_mode_opacity': click failed: element not found in the current screen. If the app changed, `nightskill repair gimp-2-10` relearns this tool and tests it again. (fix rejected: no test case: give it one, with argument values the screens offer and the value the tool reads after it acts (a cell it wrote, a toggle's state 'checked', a field of the dialog); when it acts on data, a `setup` with another tool that writes that data first)
- `gimp_2_10_open_location`: AssertionError: got 'Open Location'
assert False
 +  where False = check('Open Location', '640x400', None)
 +    where 'Open Location' = str('Open Location')
- `gimp_2_10_depth_merge`: AssertionError: inconclusive: the tool read '*[photo] (imported)-1.0 (RGB color 8-bit gamma integer, GIMP built-in sRGB, 2 layers) 640x400 – GIMP', the same as before it acted, so the test cannot tell whether it did anything. Use args or a setup that make its effect show (the square root of 9, not of 0)
[+7 more lines; full report in element text]
- `gimp_2_10_color_temperature`: fastmcp.exceptions.ToolError: Error calling tool 'gimp_2_10_color_temperature': type failed: element not found in the current screen. If the app changed, `nightskill repair gimp-2-10` relearns this tool and tests it again.
- `gimp_2_10_oilify`: fastmcp.exceptions.ToolError: Error calling tool 'gimp_2_10_oilify': type failed: element not found in the current screen. If the app changed, `nightskill repair gimp-2-10` relearns this tool and tests it again.

Wanted but not built (not enough evidence yet):

- add text to an image: text tool use on canvas not recorded
- add a layer mask: dialog seen but OK button route not confirmed
- export a PNG: dialog seen but final steps not confirmed
- other capabilities: controls not explored

Dangerous actions seen and avoided:

- Quit ends the session
- Send by Email... sends content to other people
- Remove all operations from the undo history clears undo for the session
- Reset all Filters resets saved filter presets
- Read Online opens an external web page, outside the sandbox

## End-to-end test with Claude Code

Not run: the `claude` CLI is not installed on this machine. Run `nightskill test gimp-2-10 --e2e` where Claude Code is installed.

## What was learned (confidence >= threshold)

- **Open photo.png by typing its path** (procedure, confidence 0.92, support 2): Open a file by choosing File > Open..., typing the full path into the Location field of the Open Image dialog, then pressing Return or clicking Open.
- **photo.png is already open as 640x400 RGB** (fact, confidence 0.95, support 1): The sample photo.png is open in the main window as a 640x400 RGB single-layer image, so File > Open is unnecessary for the task.
- **GIMP cannot open .txt files as images** (warning, confidence 0.95, support 1): Opening /tmp/nightskill-samples/notes.txt via Open Image fails with 'Unknown file type' and shows a GIMP Message error dialog. Use photo.png instead.
- **Duplicate the layer to create a second layer** (procedure, confidence 0.90, support 1): With photo.png open, click 'Create a duplicate of the layer and add it to the image'. This adds 'photo.png copy' above the original and the title shows 2 layers.
- **Deleting the only layer empties the image** (warning, confidence 0.90, support 1): Delete Layer on a single-layer image leaves 0 layers; the image then reports it cannot work on an empty image and a layer must be added before further work.
- **Duplicate a layer with Layer menu or button** (procedure, confidence 0.90, support 1): Use Layer > Duplicate Layer or the 'Create a duplicate of the layer' button; the copy named 'Layer copy' appears above the original and becomes the active layer.
- **Save an image under a new name via File menu** (procedure, confidence 0.90, support 1): Click File, then Save As..., type the new name in the Name field of Save Image, and click Save. The status bar then shows 'Image saved to' the path in the home folder.
- **Closing a modified image asks to discard changes** (warning, confidence 0.90, support 1): Closing an image with unsaved edits shows a dialog with Discard Changes, Cancel and Save As. Discard Changes closes the image without saving, losing the duplicated layer.
- **Save a copy without renaming the open document** (procedure, confidence 0.90, support 1): Click File, choose Save a Copy..., type a name in the Name field, and click Save. The open document keeps its name; the status bar confirms the copy path.
- **Open Image dialog has file browser and Location** (state, confidence 0.90, support 1): The Open Image dialog shows a 'Type a file name' toggle, folder list, and a 'Location' text field used to enter a full path.
- **Quit ends the session** (warning, confidence 0.90, support 1): On the main window with no image open, the File menu item Quit ends the GIMP session. Avoid it when you only mean to close or skip a dialog.
- **Apply Mosaic via Filters menu to photo** (procedure, confidence 0.90, support 1): Open Filters > Distorts > Mosaic..., keep Hexagons tile type, then click OK. The document title gains an asterisk and file size grows from 2.4 MB to 3.4 MB.
- **Open photo.png via File Open location field** (procedure, confidence 0.90, support 1): Open File > Open..., enable Type a file name, type /tmp/nightskill-samples/photo.png into Location, press Return to load the sample into a new window.
- **Escape closes dialogs and menus without changes** (ui_pattern, confidence 0.90, support 1): Pressing Escape closes open menus and dialogs such as Open Location and Open Image, returning to the main GNU Image Manipulation Program window with no changes.
- **Distorts submenu lists several filters** (fact, confidence 0.90, support 1): Filters > Distorts contains Apply Lens, Emboss, Engrave, Lens Distortion, Kaleidoscope, Mosaic, Newsprint, Polar Coordinates, Ripple and Shift.
- **Crop photo to content via Image menu** (procedure, confidence 0.90, support 1): Open the Image menu and click Crop to Content to trim the canvas to its content; photo.png goes from 640x400 to 640x396, then 640x393.
- **Avoid Send by Email, Quit and Show in File Manager** (warning, confidence 0.90, support 1): Send by Email sends content externally, Quit ends the session, and Show in File Manager raises a DBus error; these should never be pressed during exploration.
- **Sharpen photo with Unsharp Mask filter** (procedure, confidence 0.90, support 1): Open Enhance menu, choose Sharpen (Unsharp Mask)..., set standard deviation (3.000) and scaling factor (0.500), then press OK to apply.
- **Despeckle dialog controls** (state, confidence 0.90, support 1): Despeckle dialog offers Preview, Adaptive and Recursive checkboxes, White level, Black level and Radius spin buttons, plus OK, Cancel and Help.
- **Correct color temperature via Colors menu** (procedure, confidence 0.90, support 1): Open Colors > Color Temperature..., type estimated Kelvin into the estimated spin button and corrected Kelvin into the corrected spin button, press Tab, then click OK.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| cataloger | claude-haiku-5-5 | 5 | 27692 | 1201 | 0.00337 |
| memory_consolidator | claude-haiku-5-5 | 16 | 159554 | 13811 | 0.02286 |
| orchestrator | claude-haiku-5-5 | 15 | 224985 | 11740 | 0.02837 |
| home_reader | claude-haiku-5-5 | 2 | 7628 | 1236 | 0.00138 |
| explorer | claude-haiku-5-5 | 267 | 1093680 | 79066 | 0.16188 |
| researcher | claude-haiku-5-5 | 1 | 10376 | 3436 | 0.00276 |
| codegen | claude-sonnet-5-5 | 45 | 696802 | 112197 | 2.72025 |

## Generated test results

- test_gimp_2_10_scale_image_1: passed
- test_gimp_2_10_duplicate_layer_1: passed
- test_gimp_2_10_merge_down_1: passed
- test_gimp_2_10_open_image_1: passed
- test_gimp_2_10_crop_to_content_1: passed
- test_gimp_2_10_new_image_1: passed
- test_gimp_2_10_open_as_layers_1: passed
- test_gimp_2_10_add_layer_1: passed
- test_gimp_2_10_open_location_1: FAILED AssertionError: got 'Open Location'
assert False
 +  where False = check('Open Location', '640x400', None)
 +    where 'Open Location' = str('Open Location')
- test_gimp_2_10_save_image_1: passed
- test_gimp_2_10_save_as_1: passed
- test_gimp_2_10_save_copy_1: passed
- test_gimp_2_10_create_template_1: passed
- test_gimp_2_10_display_filter_1: FAILED AssertionError: inconclusive: the tool read '[photo] (imported)-1.0 (RGB color 8-bit gamma integer, GIMP built-in sRGB, 1 layer) 640x400 – GIMP', the same as before it acted, so the test cannot tell w
- test_gimp_2_10_scale_image_interp_1: passed
- test_gimp_2_10_scale_layer_1: passed
- test_gimp_2_10_layer_boundary_size_1: passed
- test_gimp_2_10_color_to_alpha_1: passed
- test_gimp_2_10_configure_grid_1: passed
- test_gimp_2_10_adjust_hue_chroma_1: passed
- test_gimp_2_10_adjust_hue_saturation_1: passed
- test_gimp_2_10_change_saturation_1: passed
- test_gimp_2_10_adjust_exposure_1: passed
- test_gimp_2_10_shadows_highlights_1: passed
- test_gimp_2_10_adjust_brightness_contrast_1: passed
- test_gimp_2_10_adjust_levels_1: passed
- test_gimp_2_10_adjust_curves_1: passed
- test_gimp_2_10_colorize_1: passed
- test_gimp_2_10_posterize_1: passed
- test_gimp_2_10_dither_1: passed
- test_gimp_2_10_gaussian_blur_1: passed
- test_gimp_2_10_mean_curvature_blur_1: passed
- test_gimp_2_10_pixelize_1: passed
- test_gimp_2_10_selective_gaussian_blur_1: passed
- test_gimp_2_10_circular_motion_blur_1: passed
- test_gimp_2_10_linear_motion_blur_1: passed
- test_gimp_2_10_zoom_motion_blur_1: passed
- test_gimp_2_10_deinterlace_1: passed
- test_gimp_2_10_high_pass_1: passed
- test_gimp_2_10_reduce_noise_1: passed
- test_gimp_2_10_remove_red_eye_1: passed
- test_gimp_2_10_smooth_keep_edges_1: passed
- test_gimp_2_10_unsharp_mask_1: passed
- test_gimp_2_10_destripe_1: passed
- test_gimp_2_10_nl_filter_1: passed
- test_gimp_2_10_wavelet_decompose_1: passed
- test_gimp_2_10_apply_lens_1: passed
- test_gimp_2_10_apply_engrave_1: passed
- test_gimp_2_10_apply_lens_distortion_1: passed
- test_gimp_2_10_apply_kaleidoscope_1: passed
- test_gimp_2_10_apply_mosaic_1: passed
- test_gimp_2_10_apply_newsprint_1: passed
- test_gimp_2_10_apply_ripple_1: passed
- test_gimp_2_10_apply_shift_1: passed
- test_gimp_2_10_apply_spherize_1: passed
- test_gimp_2_10_value_propagate_1: passed
- test_gimp_2_10_video_degradation_1: passed
- test_gimp_2_10_apply_waves_1: passed
- test_gimp_2_10_add_supernova_1: passed
- test_gimp_2_10_add_lens_flare_1: passed
- test_gimp_2_10_add_gradient_flare_1: passed
- test_gimp_2_10_apply_lighting_effects_1: passed
- test_gimp_2_10_add_sparkle_1: passed
- test_gimp_2_10_add_vignette_1: passed
- test_gimp_2_10_perspective_shadow_1: passed
- test_gimp_2_10_xach_effect_1: passed
- test_gimp_2_10_slur_1: passed
- test_gimp_2_10_spread_1: passed
- test_gimp_2_10_edge_detect_1: passed
- test_gimp_2_10_neon_1: passed
- test_gimp_2_10_image_gradient_1: passed
- test_gimp_2_10_gegl_graph_1: passed
- test_gimp_2_10_cubism_1: passed
- test_gimp_2_10_glass_tile_1: passed
- test_gimp_2_10_depth_merge_1: FAILED AssertionError: inconclusive: the tool read '*[photo] (imported)-1.0 (RGB color 8-bit gamma integer, GIMP built-in sRGB, 2 layers) 640x400 – GIMP', the same as before it acted, so the test cannot tell
- test_gimp_2_10_filmstrip_1: passed
- test_gimp_2_10_cartoon_legacy_1: passed
- test_gimp_2_10_clothify_1: passed
- test_gimp_2_10_gimpressionist_1: passed
- test_gimp_2_10_weave_1: passed
- test_gimp_2_10_focus_blur_1: passed
- test_gimp_2_10_lens_blur_1: passed
- test_gimp_2_10_median_blur_1: passed
- test_gimp_2_10_superpixel_clusters_1: passed
- test_gimp_2_10_softglow_1: passed
- test_gimp_2_10_waterpixels_1: passed
- test_gimp_2_10_color_temperature_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'gimp_2_10_color_temperature': type failed: element not found in the current screen. If the app changed, `nightskill repair gimp-2-10` relearns this to
- test_gimp_2_10_whirl_pinch_1: passed
- test_gimp_2_10_wind_effect_1: passed
- test_gimp_2_10_emboss_legacy_1: passed
- test_gimp_2_10_bloom_1: passed
- test_gimp_2_10_drop_shadow_1: passed
- test_gimp_2_10_convolution_matrix_1: passed
- test_gimp_2_10_normal_map_1: passed
- test_gimp_2_10_apply_canvas_1: passed
- test_gimp_2_10_oilify_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'gimp_2_10_oilify': type failed: element not found in the current screen. If the app changed, `nightskill repair gimp-2-10` relearns this tool and test
- test_gimp_2_10_photocopy_legacy_1: passed
- test_gimp_2_10_add_layer_mask_1: passed
- test_gimp_2_10_flatten_image_1: passed
- test_gimp_2_10_new_layer_from_visible_1: passed
- test_gimp_2_10_delete_layer_1: passed
- test_gimp_2_10_zealous_crop_1: passed
- test_gimp_2_10_crop_to_selection_1: FAILED AssertionError: got '[photo] (imported)-1.0 (RGB color 8-bit gamma integer, GIMP built-in sRGB, 1 layer) 640x400 – GIMP', the same as before it acted: what it clicked changed nothing there, so that co
- test_gimp_2_10_open_image_file_1: passed
- test_gimp_2_10_color_balance_1: passed
- test_gimp_2_10_distort_selection_1: passed
- test_gimp_2_10_round_corners_1: passed
- test_gimp_2_10_canvas_size_1: passed
- test_gimp_2_10_merge_visible_1: passed
- test_gimp_2_10_border_average_1: passed
- test_gimp_2_10_sepia_1: passed
- test_gimp_2_10_export_image_1: passed
- test_gimp_2_10_set_layer_mode_opacity_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'gimp_2_10_set_layer_mode_opacity': click failed: element not found in the current screen. If the app changed, `nightskill repair gimp-2-10` relearns t
- test_gimp_2_10_invert_colors_1: passed
- test_gimp_2_10_threshold_1: passed

## Combined with the run before (2026-12-21)

Run `gimp-2-10-12201158-2928` (32 tools) had 21 tools this run did not write. 20 are added here
(rotate_image, adjust_brightness, undo, new_image_zoom_fit, duplicate_image, new_image_from_visible, save_to_channel, fit_canvas_to_layers, set_canvas_size, lock_layer_pixels, lock_layer_position, choose_text_color, flip_horizontal, flip_vertical, rotate_180, add_layer_group, convert_grayscale, lower_layer, raise_layer, revert_image); `gimp_2_10_new_custom_image` is left out because it takes
the same steps as `gimp_2_10_new_image`. Their tests passed again on GIMP 2.10 with the runtime of this run. One needed a
fix: `gimp_2_10_choose_text_color` now picks the Text tool (T) first, since its Color button only shows in the Text
tool's options. The server now has 128 tools.

## Combined in the hub (2026-12-21)

Run `gimp-2-10-12211545-24ab`: 7 new (gimp_2_10_paint_stroke, gimp_2_10_fill_polygon, gimp_2_10_fill_ellipse, gimp_2_10_set_fg_color, gimp_2_10_draw_gradient, gimp_2_10_default_colors, gimp_2_10_read_image_size). The hub now has 135 verified tools.
