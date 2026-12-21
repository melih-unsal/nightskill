# nightskill report: OpenRocket

- Run: `openrocket-12211953-9002`  
- Generated: 2026-12-21T20:20:10+00:00  
- Run cost: $0.2906 (budget $2.00)  
- App graph: 97 screens, 267 actions tried, 0 dangerous actions avoided  
- Not explored yet: 12 menus, tabs and buttons (check box 'Show Legacy Database', check box 'Automatic', check box 'Always launch directly up-wind or down-wind', check box 'Use International Standard Atmosphere', check box 'Show CG/CP' and 7 more)

## Verified tools

| Tool | Parameters | Description |
|---|---|---|
| `openrocket_set_nose_cone` | length: number | Sets the nose cone length (and optionally the shape) in the Nose Cone configuration dialog and applies it with OK. Returns the Length now shown after reopening is not needed; returns the design window title. |
| `openrocket_set_body_tube_length` | length: number | Sets the body tube length in the Body Tube configuration dialog and applies it with OK. Returns the design window title. |
| `openrocket_set_fins` | count: integer | Sets the number of fins of the trapezoidal fin set and applies it with OK. Returns the design window title. |
| `openrocket_list_motors` | - | Lists the motor mounts and their motors of the current flight configuration on the Motors & Configuration tab. |
| `openrocket_list_configurations` | - | Lists the flight configurations and the motors mounted in the open design on the Motors & Configuration tab. Returns the visible configuration label and motors such as [A8-3] and [B4-4]. |
| `openrocket_read_file_name` | - | Reads the window title of the open design, which holds the design name and its file name. Returns the window title. |
| `openrocket_run_simulations` | - | Runs all flight simulations of the open design on the Flight simulations tab. Returns the simulation rows with name, configuration, apogee, max velocity, time to apogee, flight time and optimum delay. |
| `openrocket_save_design_as` | file_name: string | Saves the open design under a new bare file name in the Documents folder. Returns the window title showing the new file name. |

## Skipped or failed

- `openrocket_new_simulation`: AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Simulation 6', None)
 +    where '[]' = str('[]') (fix rejected: its test expects 'simulation', the label of a control the tool clicks, which is shown whatever the tool did: expect a value that depends on the tool's input or on data the test setup created)

## End-to-end test with Claude Code

Status: **failed**. Task: Use the nightskill-openrocket MCP tools to do this: Sets the nose cone length (and optionally the shape) in the Nose Cone configuration dialog and applies it with OK. Returns the Length now shown after reopening is not needed; returns the design window title. Arguments: {"length": 12}. Reply with the result only.
Expected `*`, answer: '*A simple model rocket (nightskill-test2.ork)*'

## What was learned (confidence >= threshold)

- **File menu contents** (fact, confidence 0.98, support 5): The File menu lists New, Open, Open recent, Open example, Import, Save, Save as, Export as, Print design info, Properties, Close design and Quit.
- **Rocket window page tabs** (fact, confidence 0.87, support 3): The Rocket window has page tabs Rocket design, Motors & Configuration and Flight simulations. Rocket design holds the component buttons Edit, Duplicate, Stage, Nose Cone, Body Tube and Transition.
- **Open example design when design already loaded** (procedure, confidence 0.72, support 2): When the Rocket window already holds a design with components, skip the sample-file step and open the example via File > Open Example.
- **Edit nose cone length via configuration dialog** (procedure, confidence 0.90, support 1): Select the Nose cone tree row in Rocket design, click Edit, type the new value into the Length spin button, press Tab, then click OK. The window title gains an asterisk.
- **Create and run a new simulation** (procedure, confidence 0.90, support 1): On Flight simulations, click 'New simulation', accept the default flight configuration combo box, click 'OK', then click 'Run simulations'. Read the row once it shows Up to date.
- **Read mounted motors on Motors & Configuration tab** (procedure, confidence 0.90, support 1): Click page tab 'Motors & Configuration' from the Rocket design tab; the Motors sub-tab lists mounts Body tube, Inner Tube with motors [A8-3] and [B4-4] and a Flight configuration label [C6-5].
- **Body tube has mounts A8-3 and B4-4** (fact, confidence 0.90, support 1): On Motors & Configuration with Body tube selected, the Motors sub-tab lists the Body tube mounts: Inner Tube holds [A8-3] and Mass Components holds [B4-4].
- **Save design under a new bare filename** (procedure, confidence 0.90, support 1): Press Ctrl+Shift+S, type only the bare filename (e.g. result.ork) into File Name:, click Save. Typing a path with slashes gives 'Illegal filename'. Window title then shows the new name.
- **Delete simulations removes stored results** (warning, confidence 0.90, support 1): Delete simulations on the Flight simulations tab removes stored simulation results. Do not press it while only reading data.
- **Flight simulations tab shows empty results table** (state, confidence 0.90, support 1): The Flight simulations page tab shows a New simulation button and an empty results table with columns such as Name, Configuration, Apogee, Max. velocity, and Flight time.
- **Save As rejects full paths with slashes** (warning, confidence 0.90, support 1): Typing a path such as /tmp/nightskill-samples/result.ork into File Name: and clicking Save opens 'Illegal filename'. Enter only a bare filename like result.ork instead.
- **Slash in filename causes Illegal filename error** (warning, confidence 0.90, support 1): Save As rejects File Name values containing '/' with an 'Illegal filename' dialog; OK returns to the Save dialog. Only a plain name in the current folder works.
- **Window title shows current file name and modification** (fact, confidence 0.90, support 1): The window title shows the current design file name, e.g. 'A simple model rocket (result.ork)'. An asterisk prefix marks unsaved modifications.
- **Full path in File Name triggers Illegal filename** (warning, confidence 0.90, support 1): Typing '/tmp/nightskill-samples/result.ork' into File Name: and clicking Save shows 'Illegal filename' because '/' is not allowed. Click OK to return to the Save as dialog.
- **Motors & Configuration requires a motor mount** (state, confidence 0.90, support 1): Motors & Configuration shows 'No motor mounts defined' until a tube is selected as a motor mount in the left component list on the Rocket design tab.
- **File exists prompt asks to overwrite** (state, confidence 0.90, support 1): Saving to an existing filename opens a File exists dialog asking whether to overwrite, with Yes and No buttons. Yes overwrites and returns to the design window.
- **Body Tube configuration dialog for component edits** (state, confidence 0.85, support 1): Opened by Edit on the selected Body tube row, the General tab holds Length, outer and inner diameter, wall thickness and component mass. OK returns to the Rocket design tab.
- **OK marks the design modified** (fact, confidence 0.85, support 1): Clicking OK in Nose Cone configuration returns to the main window and adds an asterisk to the window title, marking the design as modified; reopening Edit shows the changed length persisted.
- **Edit a component's dimensions in Rocket design** (procedure, confidence 0.85, support 1): Select the component row in the tree first, then click Edit; type a new value in the field, press Tab to apply, then click OK to keep the change.
- **Motors page lists mounts and motors** (state, confidence 0.85, support 1): The Motors page shows mounts Body tube and Inner Tube with motors [A8-3] and [B4-4] for the current configuration, plus Select motor, Delete motor, Select ignition and Reset ignition buttons.

## Cost breakdown

| Role | Model | Calls | Input tokens | Output tokens | USD |
|---|---|---|---|---|---|
| cataloger | claude-haiku-5-5 | 6 | 13129 | 836 | 0.00173 |
| orchestrator | claude-haiku-5-5 | 5 | 46059 | 4119 | 0.00667 |
| home_reader | claude-haiku-5-5 | 1 | 4604 | 523 | 0.00072 |
| codegen | claude-sonnet-5-5 | 2 | 45761 | 1936 | 0.11539 |
| task_planner | claude-sonnet-5-5 | 1 | 2789 | 437 | 0.00995 |
| memory_consolidator | claude-haiku-5-5 | 6 | 59230 | 4351 | 0.00810 |
| task_explorer | claude-haiku-5-5 | 171 | 845475 | 73007 | 0.13176 |
| researcher | claude-haiku-5-5 | 19 | 92826 | 14047 | 0.01631 |

## Generated test results

- test_openrocket_set_nose_cone_1: passed
- test_openrocket_set_body_tube_length_1: passed
- test_openrocket_set_fins_1: passed
- test_openrocket_new_simulation_1: FAILED AssertionError: got '[]'
assert False
 +  where False = check('[]', 'Simulation 6', None)
 +    where '[]' = str('[]')
- test_openrocket_list_motors_1: passed
- test_openrocket_list_configurations_1: passed
- test_openrocket_read_file_name_1: passed
- test_openrocket_run_simulations_1: passed
- test_openrocket_save_design_as_1: passed

## Combined in the hub (2026-12-21)

Run `openrocket-12211903-fb67`: 4 already in the hub (openrocket_save_design_as, openrocket_run_simulations, openrocket_list_configurations, openrocket_read_file_name). The hub now has 8 verified tools.

## Combined in the hub (2026-12-21)

Run `openrocket-12211917-db03`: 4 already in the hub (openrocket_save_design_as, openrocket_run_simulations, openrocket_list_configurations, openrocket_read_file_name). The hub now has 8 verified tools.
