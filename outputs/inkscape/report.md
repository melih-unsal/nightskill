# nightskill report: Inkscape
- Last verified: 2026-12-24 (10 of 10 tools passed their tests)  

10 tools, taught one task at a time with `nightskill teach` and tested on Inkscape 1.2.2 (2026-12-24). Every tool passed its tests on a fresh copy of the app.

| Tool | What it does | Tests |
|---|---|---|
| `inkscape_make_qr_code` | Creates a QR code of a given text or link in the open Inkscape document, placed on the page | 2 passed |
| `inkscape_set_size` | Selects everything in the drawing and sets its width and height to the given values | 2 passed |
| `inkscape_move_to` | Moves everything in the open Inkscape drawing to a given X and Y position on the page by selecting all and typing the coordinates into the toolbar | 2 passed |
| `inkscape_make_calendar` | Creates a calendar page for one month of a given year in the open Inkscape document, using the Render Calendar extension | 2 passed |
| `inkscape_fit_page_to_drawing` | Selects all objects in the drawing and resizes the page to fit them exactly | 1 passed |
| `inkscape_rotate_drawing` | Rotates all objects in the open Inkscape drawing 90 degrees clockwise by selecting everything and using the Object menu rotate command | 1 passed |
| `inkscape_save_as` | Saves the open drawing as an SVG file at a given full file path, using Save As in the File menu | 2 passed |
| `inkscape_export_png` | Exports the drawing of the open Inkscape document as a PNG picture to a given file path | 2 passed |
| `inkscape_set_page_size` | Sets the width and height of the page in Inkscape's Document Properties | 2 passed |
| `inkscape_set_opacity_of_all_objects` | Selects all objects in the open Inkscape document and sets their opacity to a given percentage | 2 passed |
