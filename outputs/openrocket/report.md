# nightskill report: OpenRocket

- Run: `openrocket-12212330-fa1c`  
- Generated: 2026-12-22T01:39:21+00:00  
- Run cost: $1.6824 (budget $2.00)  
- App graph: 221 screens, 587 actions tried, 0 dangerous actions avoided  
- Not explored yet: 14 menus, tabs and buttons (task 'Show center of gravity and center of pressure' (how: Tick the Show CG/CP checkbox), task 'Show design warnings' (how: Tick the Show warnings checkbox in the status bar), task 'Zoom the rocket drawing' (how: Use the zoom out and zoom in buttons or the Zoom combo), push button 'All', push button 'None' and 9 more)

The run verified 27 tools. Afterwards a false alarm in the check for windows a tool left open was fixed (a changed
document's title starts with `*`), and all tools were tested again without a model: the 27 passed again, and 4 more
(`openrocket_read_rocket_optimization`, `openrocket_save_as_overwrite`, `openrocket_scale_design`,
`openrocket_set_ignition`). This folder ships those 31, and three more that
`nightskill teach` made on 2026-12-31: `openrocket_find_motors`, `openrocket_choose_motor` and
`openrocket_set_ignition_delay`. The tube and the motor configuration were then made parameters by hand, so that they work
on any design, and the tests ran again on the example design without a model. The survey found 420 settings on 19 forms and proved 132.

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `openrocket_read_simulations` | - | Reads the Flight simulations table: each simulation's name and motor with its results (apogee, max velocity, time to apogee, flight time, optimum delay) as records. |
| `openrocket_set_motor` | motor: string | Sets the motor of the current flight configuration, e.g. [B4-4]. Returns the selected configuration shown in the Flight configuration combo box. |
| `openrocket_read_configuration` | item: string | Reads every setting of a row of 'Rocket design' without changing it. item: A simple model rocket, Sustainer, Nose cone, Body tube, Parachute, Shock cord, Wadding, Launch lug, Trapezoidal fin set, Centering ring, Inner Tube, Engine block. |
| `openrocket_read_simulation` | item: string | Reads every setting of a row of 'Flight simulations' without changing it. |
| `openrocket_read_scale_design` | - | Reads the window 'Scale design' and its fields, without changing anything. |
| `openrocket_read_component_analysis` | - | Reads the window 'Component analysis': its tables General, Stability, Drag characteristics, Roll dynamics and its fields, without changing anything. |
| `openrocket_read_openrocket_debug_log` | - | Reads the window 'OpenRocket debug log': its table and its fields, without changing anything. |
| `openrocket_add_simulation` | windspeed: string, altitude: string | Adds a new flight simulation with the given average windspeed and launch altitude, runs it, and returns the simulations table. |
| `openrocket_run_simulations` | - | Runs all flight simulations and returns the refreshed results table with each simulation's name, motor, apogee, velocity and times. |
| `openrocket_set_stage` | override_mass: boolean, override_center_of_gravity_cg: boolean, override_coefficient_of_drag_cd: boolean, item: string | Changes any settings of 'Sustainer' in one call: Override mass, Override center of gravity CG, Override coefficient of drag CD. Give only what should change. openrocket_read_configuration shows them all. |
| `openrocket_set_nose_cone` | nose_cone_shape: string, length: number, base_diameter: number, wall_thickness: number, filled: boolean, flip_to_tail_cone: boolean, component_material: string, component_finish: string, diameter: number, shoulder_length: number, thickness: number, end_capped: boolean, override_mass: boolean, override_center_of_gravity_cg: boolean, override_coefficient_of_drag_cd: boolean, use_default_color: boolean, use_separate_appearance_for_outside_and: boolean, use_default: boolean, item: string | Changes any settings of 'Nose cone' in one call: Nose cone shape, Length, Base diameter, Wall thickness, Filled, Flip to tail cone, Component material, Component finish and 10 more. Give only what should change. openrocket_read_configuration shows them all. |
| `openrocket_set_body_tube` | length: number, outer_diameter: number, automatic: boolean, inner_diameter: number, filled: boolean, component_material: string, component_finish: string, this_component_is_a_motor_mount: boolean, override_mass: boolean, override_center_of_gravity_cg: boolean, override_coefficient_of_drag_cd: boolean, use_default_color: boolean, use_separate_appearance_for_outside_and: boolean, use_default: boolean, repeat: string, item: string | Changes any settings of 'Body tube' in one call: Length, Outer diameter, Automatic, Inner diameter, Filled, Component material, Component finish, This component is a motor mount and 7 more. Give only what should change. openrocket_read_configuration shows them all. |
| `openrocket_set_parachute` | diameter: number, material: string, drag_coefficient_cd: number, number_of_lines: number, line_length: number, position_relative_to: string, packed_length: number, packed_diameter: number, automatic: boolean, radial_distance: number, radial_direction: number, override_mass: boolean, override_center_of_gravity_cg: boolean, override_coefficient_of_drag_cd: boolean, use_default_color: boolean, use_default: boolean, item: string | Changes any settings of 'Parachute' in one call: Diameter, Material, Drag coefficient CD, Number of lines, Line length, Position relative to, Packed length, Packed diameter and 8 more. Give only what should change. openrocket_read_configuration shows them all. |
| `openrocket_set_shock_cord` | shock_cord_length: number, shock_cord_material: string, position_relative_to: string, packed_length: number, packed_diameter: number, automatic: boolean, radial_distance: number, radial_direction: number, override_mass: boolean, override_center_of_gravity_cg: boolean, override_coefficient_of_drag_cd: boolean, use_default_color: boolean, use_default: boolean, item: string | Changes any settings of 'Shock cord' in one call: Shock cord length, Shock cord material, Position relative to, Packed length, Packed diameter, Automatic, Radial distance, Radial direction and 5 more. Give only what should change. openrocket_read_configuration shows them all. |
| `openrocket_set_mass_component` | mass_type: string, mass: number, approximate_density: number, length: number, diameter: number, automatic: boolean, position_relative_to: string, radial_distance: number, radial_direction: number, override_mass: boolean, override_center_of_gravity_cg: boolean, override_coefficient_of_drag_cd: boolean, use_default_color: boolean, use_default: boolean, item: string | Changes any settings of 'Wadding' in one call: Mass type, Mass, Approximate density, Length, Diameter, Automatic, Position relative to, Radial distance and 6 more. Give only what should change. openrocket_read_configuration shows them all. |
| `openrocket_set_launch_lug` | length: number, outer_diameter: number, inner_diameter: number, thickness: number, instance_count: number, instance_separation: number, position_relative_to: string, rotation: number, component_material: string, component_finish: string, override_mass: boolean, override_center_of_gravity_cg: boolean, override_coefficient_of_drag_cd: boolean, use_default_color: boolean, use_separate_appearance_for_outside_and: boolean, use_default: boolean, item: string | Changes any settings of 'Launch lug' in one call: Length, Outer diameter, Inner diameter, Thickness, Instance Count, Instance Separation, Position relative to, Rotation and 8 more. Give only what should change. openrocket_read_configuration shows them all. |
| `openrocket_set_trapezoidal_fin_set` | number_of_fins: number, fin_cant: number, root_chord: number, tip_chord: number, height: number, sweep_length: number, sweep_angle: number, fin_cross_section: string, thickness: number, position_relative_to: string, fin_rotation: number, component_material: string, component_finish: string, fillet_radius: number, fillet_material: string, tab_length: number, tab_height: number, tab_position: number, override_mass: boolean, override_center_of_gravity_cg: boolean, override_coefficient_of_drag_cd: boolean, use_default_color: boolean, use_separate_appearance_for_left_and_rig: boolean, use_default: boolean, item: string | Changes any settings of 'Trapezoidal fin set' in one call: Number of fins, Fin cant, Root chord, Tip chord, Height, Sweep length, Sweep angle, Fin cross section and 16 more. Give only what should change. openrocket_read_configuration shows them all. |
| `openrocket_set_centering_ring` | thickness: number, outer_diameter: number, automatic: boolean, inner_diameter: number, position_relative_to: string, component_material: string, override_mass: boolean, override_center_of_gravity_cg: boolean, override_coefficient_of_drag_cd: boolean, use_default_color: boolean, use_default: boolean, item: string | Changes any settings of 'Centering ring' in one call: Thickness, Outer diameter, Automatic, Inner diameter, Position relative to, Component material, Override mass, Override center of gravity CG and 3 more. Give only what should change. openrocket_read_configuration shows them all. |
| `openrocket_duplicate_configuration` | - | Duplicates the selected motor configuration of the design, adding a new configuration. Returns the motors table rows. |
| `openrocket_move_component_down` | component: string | Moves a component of the rocket design (e.g. Nose cone) one position down in the component tree. Returns the component tree item names in their new order. |
| `openrocket_save_design_as` | filename: string | Saves the open design under a new file name in the current folder. Returns the window title with the new name. |
| `openrocket_edit_simulation` | simulation: string, name: string, average_windspeed: string, altitude: string | Edits a simulation's name and wind and altitude conditions, then returns the simulation rows. |
| `openrocket_duplicate_component` | component: string | Duplicates a component of the rocket design tree. Returns the tree items after duplicating. |
| `openrocket_reset_launch_conditions` | - | Opens a new simulation dialog, resets launch conditions to default, then cancels. Returns the simulation rows. |
| `openrocket_save_default_launch_conditions` | - | Saves the launch conditions of a new simulation as the defaults for future simulations, then closes the dialog without adding it. Returns the simulation table rows. |
| `openrocket_delete_configuration` | - | Deletes the currently selected flight configuration. Returns the options of the Flight configuration combo box. |
| `openrocket_save_decal` | decal: string, file_name: string | Exports a decal image of the design as a PNG file. Returns the window title. |

Marked destructive (`destructiveHint`, so MCP clients ask before running them):

- `openrocket_reset_launch_conditions`: clicks push button 'Reset to default'
- `openrocket_delete_configuration`: clicks push button 'Delete Configuration'

## Skipped or failed

- `openrocket_read_deployment`: fastmcp.exceptions.ToolError: Error calling tool 'openrocket_read_deployment': click failed: element not found in the current screen. If the app changed, `nightskill repair openrocket` relearns this tool and tests it again.
- `openrocket_read_preferences`: fastmcp.exceptions.ToolError: Error calling tool 'openrocket_read_preferences': every step ran, but the window 'Discard Preference Changes' is still open: the app did not finish. The window it left open was cancelled. If the app changed, `nightskill repair openrocket` relearns this tool and tests it again.
- `openrocket_read_rocket_optimization`: fastmcp.exceptions.ToolError: Error calling tool 'openrocket_read_rocket_optimization': every step ran, but the window '*A simple model rocket (simple-rocket.ork)' is still open: the app did not finish. The window it left open was cancelled. If the app changed, `nightskill repair openrocket` relearns this tool and tests it again.
- `openrocket_set_zoom`: AssertionError: got 'Zoom', the same as before it acted: what it clicked changed nothing there, so that control may do something else (a toolbar 'Clear' that clears formatting); try another route, such as a key or a menu command
assert False
 +  where False = check('Zoom', '100', None)
 +    where ' (fix rejected: its test expects only '100' in all the visible text, which is there whatever the tool did: expect a longer, specific result)
- `openrocket_set_rocket`: fastmcp.exceptions.ToolError: Error calling tool 'openrocket_set_rocket': every step ran, but the window '*Rocket configuration' is still open: the app did not finish. The window it left open was cancelled. If the app changed, `nightskill repair openrocket` relearns this tool and tests it again.
- `openrocket_save_design`: fastmcp.exceptions.ToolError: Error calling tool 'openrocket_save_design_with_data': every step ran, but the window 'Illegal filename' is still open: the app did not finish. The window it left open was cancelled. If the app changed, `nightskill repair openrocket` relearns this tool and tests it again.
- `openrocket_toggle_click_drag_lock`: AssertionError: not repeatable: called again right after the first call it returned 'unchecked'. A tool must reach the state it needs with its own steps (close a dialog, clear an entry), not rely on a fresh app
assert False
 +  where False = check('unchecked', None, 'checked')
 +    where 'unchecked (fix rejected: parameter state is never used by a step, so the value a caller gives is ignored: put {state} where the steps type or click it (click_each_char for a keypad), or drop the parameter)
- `openrocket_set_design_properties`: fastmcp.exceptions.ToolError: Error calling tool 'openrocket_set_design_properties': every step ran, but the window '*Rocket configuration' is still open: the app did not finish. The window it left open was cancelled. If the app changed, `nightskill repair openrocket` relearns this tool and tests it (fix rejected: read of a menu item returns its label, not a result: read where results appear (text '' or text 'Standard deviation' or text 'Length', source element) or the visible text (source texts))
- `openrocket_save_as_overwrite`: fastmcp.exceptions.ToolError: Error calling tool 'openrocket_save_as_overwrite': every step ran, but the window 'A simple model rocket (simple-rocket-copy2.ork)' is still open: the app did not finish. The window it left open was cancelled. If the app changed, `nightskill repair openrocket` relearns  (fix rejected: placeholder {filename} is not a parameter)
- `openrocket_set_ignition`: fastmcp.exceptions.ToolError: Error calling tool 'openrocket_set_ignition': every step ran, but the window '*A simple model rocket (simple-rocket.ork)' is still open: the app did not finish. The window it left open was cancelled. If the app changed, `nightskill repair openrocket` relearns this tool  (fix rejected: placeholder {configuration} is not a parameter)
- `openrocket_set_deployment`: fastmcp.exceptions.ToolError: Error calling tool 'openrocket_set_deployment': every step ran, but the window '*A simple model rocket (simple-rocket.ork)' is still open: the app did not finish. The window it left open was cancelled. If the app changed, `nightskill repair openrocket` relearns this too (fix rejected: placeholder {deploys_at} is not a parameter)
- `openrocket_remove_plot`: AssertionError: got 'A simple model rocket (simple-rocket.ork)\nAssembly Components | Body Components and Fin Sets | Inner Components | Mass Components | View Type: | Zoom: | Stability: | Stages: | Flight configuration: | ° | cm | Click to select \xa0\xa0 Shift+click to select other \xa0\xa0 Double- (fix rejected: read of a push button returns its label, not a result: read where results appear (text '' or text 'Standard deviation' or text 'Length', source element) or the visible text (source texts))
- `openrocket_set_view_type`: fastmcp.exceptions.ToolError: Error calling tool 'openrocket_set_view_type': select failed: option 'Top view' not found. If the app changed, `nightskill repair openrocket` relearns this tool and tests it again. (fix rejected: its test passes view='Top view', but no menu item with that name was seen, so the click finds nothing: use one the screens show)
- `openrocket_set_fins`: fastmcp.exceptions.ToolError: Error calling tool 'openrocket_set_fins': type failed: element not found in the current screen. The window it left open was cancelled. If the app changed, `nightskill repair openrocket` relearns this tool and tests it again. (fix rejected: its test expects '*a simple model rocket', which only exists after another tool created it, but every test starts from an empty app: add `setup` calls to the TEST that create it)
- `openrocket_scale_design`: fastmcp.exceptions.ToolError: Error calling tool 'openrocket_scale_design': every step ran, but the window '*A simple model rocket (simple-rocket.ork)' is still open: the app did not finish. The window it left open was cancelled. If the app changed, `nightskill repair openrocket` relearns this tool  (fix rejected: its test expects '*a simple model rocket', which only exists after another tool created it, but every test starts from an empty app: add `setup` calls to the TEST that create it)
- `openrocket_open_design`: fastmcp.exceptions.ToolError: Error calling tool 'openrocket_save_design_as': every step ran, but the window 'Illegal filename' is still open: the app did not finish. The window it left open was cancelled. If the app changed, `nightskill repair openrocket` relearns this tool and tests it again.
- `openrocket_save_design_with_data`: fastmcp.exceptions.ToolError: Error calling tool 'openrocket_save_design_with_data': every step ran, but the window 'Illegal filename' is still open: the app did not finish. The window it left open was cancelled. If the app changed, `nightskill repair openrocket` relearns this tool and tests it again.
- `openrocket_delete_motor`: fastmcp.exceptions.ToolError: Error calling tool 'openrocket_delete_motor': click failed: element not found in the current screen. If the app changed, `nightskill repair openrocket` relearns this tool and tests it again.
- `openrocket_create_configuration`: fastmcp.exceptions.ToolError: Error calling tool 'openrocket_create_configuration': every step ran, but the window 'Select a rocket motor' is still open: the app did not finish. The window it left open was cancelled. If the app changed, `nightskill repair openrocket` relearns this tool and tests it again.
- `openrocket_delete_simulations`: AssertionError: not repeatable: called again right after the first call it returned '[{"warnings": "", "name": "Simulation 3 - too short delay", "configuration": "[C6-3]", "velocity_off_rod": "17.8 m/s", "apogee": "279 m", "velocity_at_deployment": "32 m/s", "optimum_delay": "5.99 s", "max_velocity": "95.3 m/s", "max_acceleration": "191 m/s²", "time_to_apogee": "5.42 s", "flight_time": "72.6 s", "ground_hit_velocity": "4.66 m/s"}, {"warnings": "", "name": "Simulation 4", "configuration": "[C6-5]...
[+3 more lines; full report in element text]
- `openrocket_new_design`: fastmcp.exceptions.ToolError: Error calling tool 'openrocket_new_design': every step ran, but the window 'Rocket' is still open: the app did not finish. The window it left open was cancelled. If the app changed, `nightskill repair openrocket` relearns this tool and tests it again.
- `openrocket_split_pods`: AssertionError: got '["A simple model rocket", "Sustainer", "Nose cone", "Body tube", "Parachute", "Shock cord", "Wadding", "Launch lug", "Trapezoidal fin set", "Centering ring"]', the same as before it acted: what it clicked changed nothing there, so that control may do something else (a toolbar 'Clear' that clears formatting); try another route, such as a key or a menu command
assert False
[+2 more lines; full report in element text]
- `openrocket_set_fin_shape`: it reads back text 'Height', a field it typed into, so it returns its own input: read where the result appears: the visible text (source texts) or text '' (source element) or text 'Standard deviation' (source element)
- `openrocket_add_launch_lug`: its test expects 'launch lug #', which only exists after another tool created it, but every test starts from an empty app: add `setup` calls to the TEST that create it
- `openrocket_add_inner_tube`: its test expects 'inner tube', the label of a control the tool clicks, which is shown whatever the tool did: expect a value that depends on the tool's input or on data the test setup created
- `openrocket_toggle_cg_cp`: parameter state is never used by a step, so the value a caller gives is ignored: put {state} where the steps type or click it (click_each_char for a keypad), or drop the parameter

Wanted but not built (not enough evidence yet):

- set ejection charge delay: control not seen
- save design under a file name for open saved design: Open dialog not explored

## End-to-end test with Claude Code

Status: **passed**. Task: Use the nightskill-openrocket MCP tools to do this: Reads the Flight simulations table: each simulation's name and motor with its results (apogee, max velocity, time to apogee, flight time, optimum delay) as records. Arguments: {}. Reply with the result only.
Expected `Simulation 1`, answer: '```json\n[\n  {"name": "Simulation 1", "motor": "[A8-3]", "apogee": "50.6 m", "max_velocity": "29.2 m/s", "time_to_apogee": "3.48 s", "flight_time": "15.9 s", "optimum_delay": "2.75 s"},\n  {"name": "Simulation 2", "motor": "[B4-4]", "apogee": "135 m", "max_velocity": "53.2 m/s", "time_to_apogee": "5.2'

## What was learned (confidence >= threshold)

- **Flight configuration combo lists motors per configuration** (fact, confidence 0.95, support 8): The Flight configuration combo on the Rocket design tab offers [No motors], [A8-3], [B4-4], [C6-3], [C6-5] and [C6-7], and currently reads [C6-5]. Option text includes brackets.
- **Change fin count and height via Edit** (procedure, confidence 0.84, support 3): Select the trapezoidal fin set in the Rocket design tree, click Edit, type Number of fins and Height, then click OK to apply. Cancel discards the changes.
- **Plot a Mach sweep via Component analysis** (procedure, confidence 0.92, support 2): Open Tools > Component analysis, go to the Plot / Export tab (X axis Mach number, 0 to 3, step 0.025), then press Plot to open the Component Analysis Plot window showing Total CD vs Mach number.
- **Save design under a new file name via Save As** (procedure, confidence 0.92, support 2): Press ctrl+shift+s, type the new name into 'File Name:', click Save. The window title then changes to the new file name, confirming the save.
- **Split fins replaces one fin set with copies** (warning, confidence 0.87, support 2): Split fins in the fin set dialog turns a single Trapezoidal fin set into separate fin sets #1 to #4, changing the component tree and discarding the earlier single-set edit.
- **Add a flight simulation via New simulation** (procedure, confidence 0.87, support 2): Click New simulation on Flight simulations tab, set Average windspeed and Altitude in Edit simulation, click OK; the run finishes and a new row appears in the table.
- **Remove a motor from a mount** (procedure, confidence 0.90, support 1): On Motors & Configuration, click the mount's table row, then click Delete motor; the row changes to [No motors] and the document is marked unsaved.
- **Component analysis Plot / Export tab settings** (fact, confidence 0.90, support 1): The Plot / Export tab holds X axis (Mach number), Minimum 0.000, Maximum 3.000, Step size 0.025, the Preset plot configurations combo set to Total CD vs. Mach number, and a Plot button.
- **Delete simulations asks to confirm and OK deletes data** (warning, confidence 0.90, support 1): Delete simulations opens a confirmation with Do not ask me again, OK and Cancel; OK would delete simulations, so use Cancel to keep the results.
- **Component analysis dialog configures a parameter sweep** (state, confidence 0.90, support 1): The Component analysis dialog holds General and Plot / Export tabs; Plot / Export sets the X axis, Minimum, Maximum and Step size, and Plot opens the result window.
- **Delete simulations confirmation is destructive** (warning, confidence 0.90, support 1): Edit > Cut on the Flight simulations tab opens a 'Delete simulations' confirmation with OK that deletes the simulations. Press Cancel to avoid data loss.
- **Rocket configuration dialog edits design metadata** (state, confidence 0.90, support 1): Rocket configuration holds Design name, Designer, Design type combo, Comments and Revision history. OK applies changes; Cancel discards them. Opened via Edit on rocket root or File > Properties.
- **Open Rocket configuration via File Properties** (procedure, confidence 0.90, support 1): Click menu File, then menu item Properties, to open the Rocket configuration dialog with Design name, Design type combo, Cancel and OK.
- **Motors tab is inert without motor mounts** (warning, confidence 0.90, support 1): With no motor mounts defined, the Motors & Configuration tab, its Motors sub-tab and tree items stop responding to clicks. Select a mount tube first to enable motor selection.
- **Open Component Analysis Plot from Tools menu** (procedure, confidence 0.90, support 1): From the rocket design window, click Tools, then Component analysis, then the Plot / Export tab, then Plot. A separate Component Analysis Plot window opens showing Total CD vs. Mach number.
- **Move up and Move down reorder components in tree** (ui_pattern, confidence 0.90, support 1): Select a component in the design tree, then click Move up or Move down to reorder it. The tree and fit zoom update immediately, and reversing the move restores the order.
- **Cancel prompt keeps dialog open on No** (ui_pattern, confidence 0.90, support 1): Cancel on Body Tube configuration asks 'Are you sure you want to undo adding this component?' with Yes and No. Yes discards the component; No returns to the dialog without closing it.
- **Photo Studio is reached from Tools menu** (fact, confidence 0.90, support 1): Tools > Photo Studio opens a Photo Studio window with Orientation, Environment and Effects tabs, exposing Rocket, Pitch, Yaw and Roll controls plus Mountains environment choices.
- **Select Ignition Configuration dialog sets motor ignition** (state, confidence 0.90, support 1): Opened via Select ignition on Motors & Configuration. Offers applying ignition to all configurations or only the [B4-4] override, an Ignition at combo, and OK/Cancel.
- **Save as dialog blocks other tabs until cancelled** (state, confidence 0.85, support 1): While the Save as OpenRocket ork file dialog is open, clicking page tabs such as 'Flight simulations' has no effect. Cancel must be used to return to the design window.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| memory_consolidator | claude-haiku-5-5 | 28 | 256349 | 25505 | 0.03839 |
| cataloger | claude-haiku-5-5 | 20 | 133731 | 13936 | 0.02034 |
| orchestrator | claude-haiku-5-5 | 5 | 69403 | 4449 | 0.00916 |
| l0_promoter | claude-haiku-5-5 | 3 | 4106 | 602 | 0.00071 |
| vision_fallback | claude-haiku-5-5 | 21 | 25612 | 7790 | 0.00646 |
| home_reader | claude-haiku-5-5 | 2 | 7196 | 1713 | 0.00158 |
| explorer | claude-haiku-5-5 | 439 | 2099141 | 178325 | 0.32712 |
| codegen | claude-sonnet-5-5 | 22 | 424023 | 26370 | 1.22833 |
| page_writer | claude-haiku-5-5 | 38 | 204866 | 23784 | 0.03238 |
| researcher | claude-haiku-5-5 | 21 | 90993 | 17767 | 0.01798 |

## Generated test results

- test_openrocket_read_simulations_1: passed
- test_openrocket_set_motor_1: passed
- test_openrocket_read_configuration_1: passed
- test_openrocket_read_configuration_2: passed
- test_openrocket_read_simulation_1: passed
- test_openrocket_read_deployment_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'openrocket_read_deployment': click failed: element not found in the current screen. If the app changed, `nightskill repair openrocket` relearns this t
- test_openrocket_read_scale_design_1: passed
- test_openrocket_read_preferences_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'openrocket_read_preferences': every step ran, but the window 'Discard Preference Changes' is still open: the app did not finish. The window it left op
- test_openrocket_read_preferences_2: FAILED fastmcp.exceptions.ToolError: Error calling tool 'openrocket_read_preferences': every step ran, but the window 'Discard Preference Changes' is still open: the app did not finish. The window it left op
- test_openrocket_read_component_analysis_1: passed
- test_openrocket_read_component_analysis_2: passed
- test_openrocket_read_rocket_optimization_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'openrocket_read_rocket_optimization': every step ran, but the window '*A simple model rocket (simple-rocket.ork)' is still open: the app did not finis
- test_openrocket_read_openrocket_debug_log_1: passed
- test_openrocket_set_view_type_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'openrocket_set_view_type': select failed: option 'Top view' not found. If the app changed, `nightskill repair openrocket` relearns this tool and tests
- test_openrocket_set_zoom_1: FAILED AssertionError: got 'Zoom', the same as before it acted: what it clicked changed nothing there, so that control may do something else (a toolbar 'Clear' that clears formatting); try another route, suc
- test_openrocket_add_simulation_1: passed
- test_openrocket_save_design_as_1: passed
- test_openrocket_run_simulations_1: passed
- test_openrocket_set_fins_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'openrocket_set_fins': type failed: element not found in the current screen. The window it left open was cancelled. If the app changed, `nightskill rep
- test_openrocket_set_rocket_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'openrocket_set_rocket': every step ran, but the window '*Rocket configuration' is still open: the app did not finish. The window it left open was canc
- test_openrocket_set_stage_1: passed
- test_openrocket_set_nose_cone_1: passed
- test_openrocket_set_body_tube_1: passed
- test_openrocket_set_parachute_1: passed
- test_openrocket_set_shock_cord_1: passed
- test_openrocket_set_mass_component_1: passed
- test_openrocket_set_launch_lug_1: passed
- test_openrocket_set_trapezoidal_fin_set_1: passed
- test_openrocket_set_centering_ring_1: passed
- test_openrocket_edit_simulation_1: passed
- test_openrocket_open_design_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'openrocket_save_design_as': every step ran, but the window 'Illegal filename' is still open: the app did not finish. The window it left open was cance
- test_openrocket_save_design_with_data_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'openrocket_save_design_with_data': every step ran, but the window 'Illegal filename' is still open: the app did not finish. The window it left open wa
- test_openrocket_save_decal_1: passed
- test_openrocket_scale_design_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'openrocket_scale_design': every step ran, but the window '*A simple model rocket (simple-rocket.ork)' is still open: the app did not finish. The windo
- test_openrocket_duplicate_configuration_1: passed
- test_openrocket_delete_motor_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'openrocket_delete_motor': click failed: element not found in the current screen. If the app changed, `nightskill repair openrocket` relearns this tool
- test_openrocket_create_configuration_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'openrocket_create_configuration': every step ran, but the window 'Select a rocket motor' is still open: the app did not finish. The window it left ope
- test_openrocket_save_design_1: FAILED AssertionError: inconclusive: the tool read 'A simple model rocket (simple-rocket.ork)', the same as before it acted, so the test cannot tell whether it did anything. Use args or a setup that make its
- test_openrocket_delete_simulations_1: FAILED AssertionError: not repeatable: called again right after the first call it returned '[{"warnings": "", "name": "Simulation 3 - too short delay", "configuration": "[C6-3]", "velocity_off_rod": "17.8 m/
- test_openrocket_new_design_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'openrocket_new_design': every step ran, but the window 'Rocket' is still open: the app did not finish. The window it left open was cancelled. If the a
- test_openrocket_move_component_down_1: passed
- test_openrocket_duplicate_component_1: passed
- test_openrocket_toggle_click_drag_lock_1: FAILED AssertionError: not repeatable: called again right after the first call it returned 'unchecked'. A tool must reach the state it needs with its own steps (close a dialog, clear an entry), not rely on a
- test_openrocket_split_pods_1: FAILED AssertionError: got '["A simple model rocket", "Sustainer", "Nose cone", "Body tube", "Parachute", "Shock cord", "Wadding", "Launch lug", "Trapezoidal fin set", "Centering ring"]', the same as before 
- test_openrocket_set_design_properties_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'openrocket_set_design_properties': every step ran, but the window '*Rocket configuration' is still open: the app did not finish. The window it left op
- test_openrocket_reset_launch_conditions_1: passed
- test_openrocket_save_default_launch_conditions_1: passed
- test_openrocket_delete_configuration_1: passed
- test_openrocket_save_as_overwrite_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'openrocket_save_as_overwrite': every step ran, but the window 'A simple model rocket (simple-rocket-copy2.ork)' is still open: the app did not finish.
- test_openrocket_set_ignition_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'openrocket_set_ignition': every step ran, but the window '*A simple model rocket (simple-rocket.ork)' is still open: the app did not finish. The windo
- test_openrocket_set_deployment_1: FAILED fastmcp.exceptions.ToolError: Error calling tool 'openrocket_set_deployment': every step ran, but the window '*A simple model rocket (simple-rocket.ork)' is still open: the app did not finish. The win
- test_openrocket_remove_plot_1: FAILED AssertionError: got 'A simple model rocket (simple-rocket.ork)\nAssembly Components | Body Components and Fin Sets | Inner Components | Mass Components | View Type: | Zoom: | Stability: | Stages: | Fl
