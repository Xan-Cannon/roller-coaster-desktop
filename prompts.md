# Prompt Log

Every request made to the AI coding agent while building this app, in order: the prompt word for word, what changed, and whether it worked. The agent wrote these entries as it went, and they were re-read and corrected in Entry 9. For anonymous grading, GitHub account names in prompts and results are replaced with `<account-1>` and `<account-2>`.

## Entry 0

**Prompt:**
How much of this can you do on your own?
*(Pasted with it: the assignment's eight steps.)*

**Changes:**
- None. This was before the project folder existed.
- The agent answered which steps it could do itself and which needed the user: creating the GitHub repository (the `gh` command-line tool isn't installed), the "check it yourself" steps, and the Learning Suite upload.

**Worked:**
Yes (answer only).

## Entry 1

**Prompt:**
1st step go

*(The agent found an existing beam desktop app from an earlier assignment and asked which web app to port. Follow-up prompt:)*

3, roller coaster

**Changes:**
- Created the folder `roller-coaster-desktop/` next to `roller-coaster-designer/` and ran `git init` on branch `main`.
- Added `AGENTS.md` with the standing rules: log every request in `prompts.md` (what was asked, what changed, whether it worked), keep names and NetIDs out of all files, follow `spec.md` one stage at a time, and commit only when asked.
- Added `CLAUDE.md`, which only imports `AGENTS.md`, so Claude Code also loads the rules.
- Added `.gitignore` for `.DS_Store`, `__pycache__/`, `*.pyc`, and `.venv/`.
- Added this `prompts.md`.
- No commit yet: Commit 1 (`spec.md` and `AGENTS.md`) comes in the next step.

**Worked:**
Yes. The repository is initialized with no commits. The GitHub repository is not created yet, because the `gh` command-line tool is not installed; it needs to be created on github.com and added as the remote.

## Entry 2

**Prompt:**
https://github.com/<account-1>/roller-coaster-desktop.git
*(The agent took this as: use this repository, write spec.md, and make Commit 1.)*

**Changes:**
- Added `spec.md`, adapted from the web app's spec. It has:
  - the 7 required sections (Purpose, Inputs, Calculations, Outputs, Look and feel, Validation, Out of scope)
  - a Platform section: Python 3.10+ with Tkinter, standard library only, started with `python app.py`, with files `app.py`, `physics.py` and `validate.py`
  - a New desktop features section: Feature 1, save and open `.coaster` track files; Feature 2, export ride data to CSV
  - a Build plan matching the five commits
- Validation cases in `spec.md`:
  - V1, the Validation track's valley bottom: 71.75 ft/s, 48.92 mph, 2.60 g (hand calculation)
  - V2, the straight 40° ramp at h = 60 ft: 50.73 ft/s, 34.59 mph, 0.77 g (hand calculation)
  - V3, the valley bottom with v0 = 30 mph: 84.17 ft/s, 57.39 mph, 3.20 g (hand calculation)
  - P1, an energy-conservation property check
  - P2, a mirror-symmetry property check on a new "Symmetric valley" preset
- Scope: the base port covers the web app's core. The web app's two optional features (friction and drag, rider comfort report) and its phone layouts are listed as out of scope.
- Added the GitHub repository as the `origin` remote. Commit 1 holds `spec.md`, `AGENTS.md`, `CLAUDE.md`, `.gitignore` and `prompts.md`.

**Worked:**
Yes. The hand-calculated values were checked with a short Python calculation. The Validation track geometry in `spec.md` (a 40° ramp, an R = 100 ft arc bottoming at (300 ft, 20 ft), and a 40° ramp to 80 ft) matches `buildValidationTrack()` in the web app's `index.html`.

Push to GitHub: **failed** (HTTP 403). The repository is under `<account-1>`, but this computer's saved GitHub login is a different account (`<account-2>`), which has no write access to it. Commit 1 exists locally only until this is fixed.

## Entry 3

**Prompt:**
made it under <account-2>, push it
https://github.com/<account-2>/roller-coaster-desktop.git

**Changes:**
- Changed the `origin` remote to https://github.com/<account-2>/roller-coaster-desktop.git and pushed `main`.
- No project files changed except this log.

**Worked:**
Yes. GitHub's `main` now points to Commit 1 (2cee078), the same as the local `main`. This entry and the push-failure note in Entry 2 are not committed yet; they will go into Commit 2.

## Entry 4

**Prompt:**
step 4, go. build the base tkinter port.

**Changes:**
- Added `physics.py`, the calculation engine with no Tkinter, ported from the web app's `index.html`:
  - the centripetal Catmull-Rom spline and the exact-geometry Validation track
  - 1 ft sampling of x, h, θ and κ; v² = v0² + 2g(h0 − h); n = cos θ + v²κ/g
  - the four failure checks: strict thresholds, merged ranges, no g-force checks within 10 ft of a kink, nothing checked past a rollback
  - the ride summary and the `Ride` animation class (v from energy, a = −g sin θ near v = 0, the rollback swing)
  - the editor rules, and the presets: Validation track, Gentle hills, Too intense, and a new Symmetric valley
- Added `app.py`, the Tkinter window started with `python app.py`:
  - a toolbar with Play/Resume, Pause, Reset, v0 (mph), Playback speed and Preset
  - the track canvas at equal x/y scale with a feet grid, axis titles with units, the ground line and the dashed h0 line
  - control points you drag, double-click to add, and right-click (or Control-click) to delete
  - failure sections with labelled worst-point icons, and the car tilted to the track angle
  - speed and g-force plots with labelled axes, ±limit lines, shaded failure ranges and a car cursor
  - a side panel: Selected point (typed x/y in ft, Snap to 5 ft grid), Live readouts (with units, plus the energy bar), Ride summary (PASS/FAIL badge) and a Failures table (select a row to highlight it)
  - a status line for messages
- The app uses Tkinter's "clam" theme. The native macOS theme went dark in system dark mode and hid the panel text.
- `spec.md`:
  - Symmetric valley preset changed to points (50, 130), (200, 60), (300, 80), (400, 60), (550, 130) ft, because the first layout failed the g-force checks.
  - P2 reworded: speed symmetric everywhere; g-force symmetric away from control points, where a Catmull-Rom spline's curvature jumps.
  - Described the toolbar layout, the Snap checkbox's place, the new "Pause at valley bottom" checkbox (for checking V1 by hand), and the clam theme.

**Worked:**
Yes, with notes.
- **Startup:** `python3 app.py` starts and runs with nothing printed to the terminal.
- **Scripted run:** a scripted run of the real window raised no Tkinter errors. It covered all four presets ridden to the end, selecting a failure, dragging a point, a rejected and an accepted typed point, adding a point, deleting down to the 4-point minimum, live and invalid v0, a rollback track, flat track ("straight", 1.00 g, "can't move"), and resizing to 1000 × 680 px.
- **Validation track:** the car paused at the valley bottom (s = 157.87 ft) showing 48.92 mph (71.75 ft/s), 2.60 g, R = 100.0 ft and h = 20.0 ft. The unrounded values match the web app's recorded results.
- **Screenshots:** checked by eye at 1280 × 800 and 1000 × 680. They led to these fixes:
  - the dark-mode text problem
  - the side panel being taller than the window
  - axis titles overlapping tick labels
  - failure labels overlapping each other and the axis title
- **Not yet checked:** your own look at the app, and Windows and Linux.

## Entry 5

**Prompt:**
1. the visuals are pixelated and glitchy, make them smooth and high resolution
2. step 5: Run validation and make Commit 3

**Changes:**
- **Smooth, high-resolution drawing (`app.py`):**
  - **Cause:** Tk's canvas rounds every coordinate to a whole screen point. I confirmed this with a test: a line at y = 40.5 is drawn at 41. On a Retina display a point is 2 pixels, so the track and plot curves, made of about 1,000 sub-pixel segments each, came out as beaded staircases.
  - **New `smooth_path()`:** places a curve's corners only where it crosses a whole-point grid line with the other coordinate within 0.12 px of a whole point, so rounding barely moves them. It then keeps the fewest of those corners needed to stay within 0.12 px of the true curve (Ramer–Douglas–Peucker). It is used for the track, the failure sections and both plot lines.
  - **Tried first:** plain point dropping (beads gone, but visible kinks remained) and matplotlib, which drew no sharper because it renders at standard resolution and macOS scales it up.
  - **Car:** the body is now one thick stroke, so its shape stays steady while it moves; the four-corner polygon wobbled as each corner was rounded separately.
  - **Grid:** the grid, tick labels and axis titles are drawn once and redrawn only when the window resizes.
  - **Dragging:** mouse-drag events are combined, so the track rebuilds at most once per screen update.
- **`spec.md`, Look and feel:** a "Smooth curves" line.
- **Validation (`validate.py`):** a new script that runs V1, V2, V3, P1 and P2 on `physics.py` and prints expected vs. actual with PASS/FAIL. `--markdown` prints the table for the spec. It exits with status 1 if anything fails. V1 is also run through the `Ride` animation, with the car pausing at the valley bottom.
- **`spec.md`, Validation results:** the date and environment, the 21-check table, the unrounded values against the hand calculations, and the in-app check of V1.

**Worked:**
Yes.
- **Validation:** `python3 validate.py` passes 21 of 21 checks.
  - V1: 71.75 ft/s, 48.92 mph, 2.60 g, R = 100.0 ft
  - V2: 50.73 ft/s, 34.59 mph, 0.77 g, straight
  - V3: 84.17 ft/s, 57.39 mph, 3.20 g
  - P1: energy head constant to 2.8e-14 ft
  - P2: speed symmetric to 0.0005 mph, g-force to 0.0002 g away from control points, max g 3.060 g on both sides at mirror positions within 1 ft
- **Drawing:** full-resolution screenshots show smooth track and plot curves with no beading. Redraw takes 12–20 ms per change and a ride frame about 10 ms.
- **Scripted run:** the scripted GUI run still raises no errors.
- **Your own check:** opening the app and confirming V1 yourself is still to do.

## Entry 6

**Prompt:**
run python3 app.py

**Changes:**
- None. The agent started `python3 app.py` in the background, so the window opened on the user's screen for the step 5 check of V1.

**Worked:**
Yes. The window opened and printed nothing to the terminal (no errors).

## Entry 7

**Prompt:**
step 6, go. add Feature 1, re-validate, and make Commit 4

**Changes:**
- **`physics.py`:** Feature 1 file helpers, with no Tkinter:
  - `design_to_dict`, `design_from_dict`, `save_design` and `open_design` for `.coaster` files (JSON text with the app name, format version 1, units, the Validation-track flag, v0 in mph, the snap setting, and the points in ft, one [x, y] pair per line)
  - `design_from_dict` checks every rule (4–20 points, inside the track area, x increasing by ≥ 5 ft, v0 from 0 to 60 mph, true/false settings, format not newer) and raises `DesignFileError` with a readable message
  - saving goes through a temporary file and a rename, so a failed save never leaves a half-written file
  - Validation-track files rebuild the exact geometry when opened
- **`app.py`:**
  - a File menu with Open… (Cmd/Ctrl+O), Save (Cmd/Ctrl+S), Save As… (Cmd/Ctrl+Shift+S) and Quit (Cmd/Ctrl+Q)
  - the window title shows the file name or "Untitled", with `*` for unsaved changes (and the macOS close-button dot)
  - editing points, changing v0, or toggling snapping marks the design as changed; loading a preset starts a new untitled design
  - a Save / Don't Save / Cancel dialog before Open, loading a preset, or Quit (menu, shortcut, the macOS app menu, or the window's close button); Cancel also puts the preset drop-down back
  - a bad file shows an error dialog and leaves the design unchanged, and a failed save shows an error and keeps the `*`
- **`validate.py`:** a Feature checks table after the validation cases. Two save-then-open round trips (an edited "Too intense" track, and the Validation track) and eight kinds of bad file. The script exits with status 1 if anything fails.
- **`spec.md`:** filled in Feature 1 (an example file, what counts as a change, safe saving, Validation-track files, the rules for bad files) and added the re-run results to Validation results.

**Worked:**
Yes, with notes.
- **Validation:** `python3 validate.py` passes all 21 validation checks with unchanged values, and 10 of 10 Feature 1 checks.
- **Scripted Feature 1 test:** run in the real window with no Tkinter errors. It covered:
  - the title and `*` after edits, v0 changes and snap toggles
  - Save on an untitled design going to Save As
  - a preset loaded with no changes (no prompt), and with changes: Cancel kept the design and the drop-down, Don't Save loaded the preset
  - opening the saved file (same points, v0 and snap)
  - a broken file rejected with the design unchanged
  - choosing Save in the prompt, which saved before opening
  - a Validation track file reopening as the exact track
  - a save to a folder that doesn't exist (error, still marked changed)
  - the Cmd+S shortcut
  - Quit with Cancel (window stays) and with Don't Save (window closes)
- **Other checks:** the earlier smoke test still passes. A screenshot shows the Save / Don't Save / Cancel dialog drawn correctly.
- **Not checked:** the system's own Open and Save file windows. The scripted test supplied file names in their place, so clicking through them is part of your feature test. Quitting from the macOS app menu was also not tested by script.

## Entry 8

**Prompt:**
step 7: add Feature 2, re-validate, and make Commit 5

**Changes:**
- **`physics.py`:** Feature 2 export, with no Tkinter.
  - `results_rows` gives one row per 1 ft sample over the reachable track, with s, x, h (ft), θ (deg), R (ft, blank on straight track), v (ft/s), v (mph), n (g), and a failure column naming any failure range the sample is in.
  - Values use fixed decimals, and no value is written as "-0".
  - `write_results_csv` writes UTF-8 with a byte-order mark (so Excel reads θ and the units) and one header row with units, through a temporary file and a rename.
- **`app.py`:**
  - File → Export Ride Data (CSV)… (Cmd/Ctrl+E), plus an Export CSV… button with a one-line description under the plots.
  - The suggested file name is the design's name plus "ride data.csv".
  - The status line reports the row count and says when the track past a rollback point was left out. A file that can't be written shows an error.
  - The empty failure table now reads "all checks pass" instead of a cut-off "passes every che…".
- **`validate.py`:** 9 Feature 2 checks, which export real files and read them back:
  - the byte-order mark and the header
  - the Validation track's row count (286) and valley-bottom row
  - a straight-ramp row (R blank, θ = −40°)
  - "Too intense" stopping at its rollback point (912 of 982 rows)
  - failure marking (337 rows), no "-0" values, and the first row against the model
- **`spec.md`:** filled in Feature 2 (shortcut, file name, decimals, safe writing, row count = reachable samples, the s = 158 ft valley-bottom row) and added the re-run results to Validation results.

**Worked:**
Yes, with notes.
- **Validation:** `python3 validate.py` exits with status 0. All 21 validation checks pass with unchanged values, and so do all 19 Feature checks (10 for F1, 9 for F2).
- **Scripted run:** export was tested in the real window with no Tkinter errors. It covered the button path, Cmd+E, the default file names for an untitled and a named design, Cancel, a rollback track, and an unwritable folder. It also covered the export row staying visible at the 1000 × 680 px minimum size.
- **Earlier tests:** the smoke test and the Feature 1 test still pass. A screenshot shows the Export CSV… row under the plots.
- **Not checked:** opening the CSV in Excel or Numbers. The file's contents were checked by reading it back with Python's csv module. The system Save window was supplied by the script, not clicked through.

## Entry 9

**Prompt:**
step 8, go. Polish README.md, prompts.md, and test a clean unzip

**Changes:**
- **`README.md` (new):** what the app does; what to install (Python 3.10+ with Tkinter, no `pip install` step), with notes for macOS, Homebrew, Windows and Linux; how to check Tkinter (`python3 -m tkinter`); the start command `python app.py` (or `python3 app.py`); how to run `validate.py`; a table of controls; how to check V1 by hand; the files; troubleshooting.
- **`prompts.md`, re-read and corrected:**
  - added Entry 0 (the first question, asked before the project existed)
  - added the "3, roller coaster" follow-up to Entry 1, and marked the agent's own summaries as such
  - added the missing Entry 6 ("run python3 app.py") and renumbered the later entries
  - replaced the two GitHub account names, which contain a surname, with `<account-1>` and `<account-2>`
- **Older-Python compatibility:**
  - `physics.py` now uses postponed type hints (`from __future__ import annotations`), so it also runs on Python 3.9.
  - The plots' rotated y-axis labels are skipped on Tk older than 8.6. The plot titles now carry the units ("Speed along track (mph)", "Vertical g-force along track (g)"), so no unit is lost.
- **`spec.md`, Platform:** what was tested (macOS, Python 3.15, Tk 9.0), and a note that Apple's built-in Python 3.9 can't open Tk windows.
- **Privacy:** scanned every file for the user's name and its variants, the GitHub account names, the email domain and home-folder paths. The only matches were the two account names in this log, now replaced. The zip leaves out the `.git` folder, which holds the commit author name.
- **Zip:** `roller-coaster-desktop.zip`, next to the project folder, holding the 10 project files: `app.py`, `physics.py`, `validate.py`, `spec.md`, `prompts.md`, `README.md`, `AGENTS.md`, `CLAUDE.md` and `.gitignore`. It leaves out `.git`, `__pycache__` and `.DS_Store`.
- **Extra commit:** a sixth commit beyond the five planned ones, so the GitHub repository matches the zip.

**Worked:**
Yes, with notes.
- **Clean unzip:** the zip was unzipped into a brand-new empty folder and run from there.
  - `python3 validate.py` passed 21 of 21 validation checks and 19 of 19 feature checks.
  - `python3 app.py` started and was still running after 5 s, with nothing printed to the terminal.
  - The scripted GUI, Feature 1 and Feature 2 tests passed with no errors, and the Validation track paused at 48.92 mph, 2.60 g.
- **Privacy:** a scan of the unzipped files found no name, account name, email or home-folder path.
- **Apple's built-in Python 3.9 (`/usr/bin/python3`):** `validate.py` passes there. But Apple's Tk 8.5 freezes even when opening a window with one label, so the app can't run on that Python. The README tells Mac users to install Python from python.org and explains how to spot this.
- **Accidental screenshot:** one screenshot during the unzip test caught a different app's window that was in front of the app. It was deleted at once and not used; the unzip test results above come from the scripted checks.
- **Not checked:** the user's NetID, which the agent doesn't know. The user needs to search for it. Windows and Linux were also not tested.
