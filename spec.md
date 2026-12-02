# Roller Coaster Designer (Desktop) — Spec

A Python + Tkinter desktop port of the Roller Coaster Designer web app (`../roller-coaster-designer/index.html`). The web app is the behavior reference for everything this spec does not change.

## Purpose

An interactive roller coaster track designer and ride simulator for engineering students. Users shape a 2D track, then watch a car ride it, to see how energy conservation sets speed and how track curvature sets the g-forces riders feel. The desktop version adds two things a browser page can't do well: saving and reopening track designs as files, and exporting the ride data for Excel.

## Platform

- **Language and toolkit:** Python 3.10 or newer, using Tkinter (and `tkinter.ttk`) for the window. Standard library only, so there is nothing to install with pip.
- **Start command:** `python app.py` from the project folder (`python3 app.py` on macOS).
- **Files:**

| File | Contents |
|---|---|
| `app.py` | The Tkinter window: track canvas, controls, readouts, plots, menus. Starts the app. |
| `physics.py` | Spline, sampling, physics, failure checks, presets, and file and CSV helpers. No Tkinter, so it can be tested on its own. |
| `validate.py` | Runs every validation case below and prints expected vs. actual values with PASS/FAIL. |

- **Window size:** the main window opens at 1280 × 800 px and can be resized down to 1000 × 680 px. The track canvas and plots scale with it; the toolbar and side panel keep their size.
- **Platforms tested:** macOS with Python 3.15 and Tk 9.0. The code avoids OS-specific calls, so Windows and Linux should also work, but they were not tested.
- **Apple's built-in Python:** `validate.py` also passes on that Python (3.9). The app window does not open there, because its old Tk 8.5 freezes even for a one-label test window, so `README.md` tells Mac users to install Python from python.org.

## Inputs

### Track canvas

- **World bounds:** x from 0 to 600 ft (horizontal distance), y from 0 to 250 ft (height). Fixed view, no zoom or pan.
- **Control points:** the track passes through 4 to 20 control points.
  - **Drag** a point with the mouse to move it.
  - **Add** a point by double-clicking empty canvas. It is inserted in x-order.
  - **Delete** a point by right-clicking it (Control-click also works on macOS). Not allowed below 4 points.
  - **Select** a point by clicking it.
- **Point rules (enforced while dragging and typing):**
  - x must always increase from left to right; a point cannot pass its neighbours.
  - Points stay inside the world bounds, so y ≥ 0 ft (no point below ground).
  - Neighbouring points must be at least 5 ft apart.
- **Snap to 5 ft grid:** a checkbox in the Selected point section, on by default.
- **Selected point x and y (ft):** two entry fields with an Apply button (Enter also applies). Invalid values are rejected with a message, not clamped.

### Ride settings

| Input | Unit | Default | Range |
|---|---|---|---|
| Initial speed v0 (at the first control point) | mph | 5 | 0 to 60 |
| Playback speed | × real time | 1× | 0.25×, 0.5×, 1×, 2× |

### Buttons and menus

- **Toolbar** across the top of the window: **Play** (shows **Resume** when paused), **Pause**, **Reset** (car back to the start, banner cleared), Initial speed v0, Playback speed, and Preset.
- **Pause at valley bottom (Validation track):** a checkbox under the live readouts, on by default. With the unedited Validation track and v0 = 0 mph, the car pauses exactly at the valley bottom the first time it gets there, so the readouts can be compared with validation case V1. Play resumes the ride.
- **Preset** drop-down: **Validation track**, **Gentle hills**, **Too intense** (same tracks as the web app), plus **Symmetric valley**, used by validation case P2.
- **File menu:** Open…, Save, Save As… (Feature 1), Export Ride Data (CSV)… (Feature 2), Quit.

## Calculations

The same model as the web app.

### Constants and units

- g = 32.174 ft/s²
- Lengths in ft, internal speeds in ft/s. Speed is shown in mph: mph = ft/s × 3600 / 5280.

### Track shape

- **Spline:** a centripetal Catmull-Rom spline (α = 0.5) runs through the control points. Phantom end points are reflected (2·p₀ − p₁ and 2·pₙ − pₙ₋₁) so the curve reaches the first and last control points.
- **Validation track:** built from exact pieces instead of a spline: a straight 40° ramp down from (x, 100 ft), an exact R = 100 ft circular arc with its bottom at (300 ft, 20 ft), and a straight 40° ramp up to 80 ft. The ramps meet the arc tangentially. Editing any of its points turns it into an ordinary spline track.
- **Samples:** taken every 1 ft of arc length s, plus the end of the track. At each sample the app stores x, h (height), θ (track angle, positive when climbing) and κ (signed curvature, positive in valleys). R = 1/|κ|. Because the app works with κ, straight track (κ = 0) causes no division by zero.

### Speed (energy conservation, no friction)

- v² = v0² + 2 · g · (h0 − h), where h0 is the height of the first control point.
- v = √(v²) wherever v² > 0.

### Vertical g-force

- n = cos θ + v² · κ / g (in g), the force riders feel perpendicular to the track.

### Animation

- Each frame (about 60 per second), the car moves along the track by v · Δt, where Δt = frame time × playback speed.
- Near v = 0 the app steps with along-track acceleration a = −g · sin θ instead, so the car doesn't stall.
- The car stops at the end of the track and the ride summary is shown.

### Failure checks

Every sample after the start is checked. The tests are strict, so a value exactly at a threshold passes.

| Failure | Condition | Colour |
|---|---|---|
| Rollback | v² ≤ 0 ft²/s² at any sample after the start | Orange |
| Excessive positive g | n > +4 g | Red |
| Excessive negative g | n < −1 g | Purple |
| Kink | R < 10 ft (\|κ\| > 0.1 ft⁻¹), or x stops increasing | Orange |

- Samples beyond a rollback point are unreachable, so they are not checked for g-force failures.
- **Rollback during the ride:** the car slows to 0, rolls back by energy conservation, stops at the far end of that swing or at the start, and a rollback banner appears.

### Recalculation

Everything (samples, readouts, plots, summary, failure list) recalculates on every change: dragging, typed values, adding or deleting points, changing v0, loading a preset or opening a file. This happens live while dragging.

## Outputs

### Track canvas

- The grid, labelled in ft with major lines every 50 ft, at equal x and y scale (1 ft across = 1 ft up on screen).
- The ground line at y = 0 ft, and a dashed line at h0.
- The track, the control points (selected point highlighted) and the car, tilted to the track angle θ.
- Failure ranges drawn as thick sections in their failure colour, with a label at the worst point (for example "4.8 g", "−1.3 g", "Rollback", "Kink R = 6 ft").

### Live readouts (at the car's position)

| Readout | Unit | Format |
|---|---|---|
| Speed | mph, and ft/s | 2 decimals |
| Vertical g-force | g | 2 decimals; shown in the failure colour when past a threshold |
| Height h | ft | 1 decimal |
| Track angle θ | degrees | 1 decimal |
| Radius of curvature R | ft | 1 decimal, or "straight" when \|κ\| < 1×10⁻⁴ ft⁻¹ |
| Distance along track s | ft | 1 decimal |

- **Energy bar:** kinetic and potential energy as shares of the total, with y = 0 ft as the zero for potential energy.

### Ride summary (whole track, always visible)

- Maximum speed (mph) and where it happens (s, ft).
- Maximum and minimum g-force (g) and where each happens (s, ft).
- Total track length (ft).
- PASS or FAIL, with the number of failures.

### Failure list

One line per failure: type, s range (ft) and worst value. Selecting a line highlights that range on the track and plots.

### Plots

- Speed (mph) and vertical g-force (g) against distance along the track, s (ft), drawn on Tkinter canvases.
- Labelled axes with units, dashed limit lines at +4 g and −1 g, failure ranges shaded in their colours, a gap after a rollback point, and a vertical cursor that follows the car.

## New desktop features

### Feature 1 — Save and open track designs

- **File → Save** (Cmd/Ctrl+S), **Save As…** (Cmd/Ctrl+Shift+S) and **Open…** (Cmd/Ctrl+O).
- **What's saved:** a `.coaster` file, which is JSON text holding the app name, a format version, the control points (x, y in ft), v0 (mph), the snapping setting, and whether the track is the exact Validation track. A saved file looks like this, with one [x, y] pair per line:

```json
{
  "app": "Roller Coaster Designer",
  "format_version": 1,
  "units": {"length": "ft", "speed": "mph"},
  "validation_track": false,
  "v0_mph": 5,
  "snap_to_grid": true,
  "points": [
    [20, 130],
    [150, 70],
    ...
  ]
}
```

- **Validation track files:** for these, the exact geometry is rebuilt when the file is opened, so the reopened track is still exact and still pauses at the valley bottom.
- **Safe saving:** the file is written to a temporary file first and then renamed, so a failed save never leaves a half-written design.
- **Window title:** shows the file name ("Untitled" before the first save), with a `*` when there are unsaved changes. On macOS the close button also shows its unsaved-changes dot.
- **What counts as a change:** editing points, changing v0, and toggling snapping. Loading a preset starts a new, untitled design.
- **Unsaved changes:** Open, loading a preset, Quit (menu, Cmd/Ctrl+Q or the window's close button) ask Save / Don't Save / Cancel first. Cancel leaves everything as it was, including the preset drop-down.
- **Bad files:** a file that is unreadable, from another app, from a newer format, or breaks the rules shows a readable error message and leaves the current design unchanged. The rules are 4–20 points, inside the track area, x increasing by at least 5 ft, and v0 from 0 to 60 mph.
- **Check:** saving, then opening the file again gives the same points, v0, results and failures. `validate.py` checks this and eight kinds of bad file (see Validation results).

### Feature 2 — Export ride data to CSV

- **File → Export Ride Data (CSV)…** (Cmd/Ctrl+E) and an **Export CSV…** button under the plots. The suggested file name is the design's name plus "ride data.csv".
- **What's written:** one row per 1 ft sample with these columns:
  - s (ft), x (ft), h (ft)
  - θ (deg), R (ft), shown as blank for straight track
  - v (ft/s), v (mph), n (g)
  - failure: blank, or the failure type
- **Format:** UTF-8 with a byte-order mark so Excel reads θ and the units correctly. There is a single header row with units, and no rows past a rollback point; the status line says when rows were left out.
- **Decimals:** 3 for lengths, angles and speeds, 2 for R, and 4 for n. No value is written as "-0".
- **Safe writing:** the file is written to a temporary file first, then renamed. A file that can't be written shows an error message.
- **Check:** the exported file opens in Excel or Numbers, and its row count equals the number of reachable samples. The valley-bottom row of the Validation track (s = 158 ft) shows 71.75 ft/s, 48.92 mph and 2.60 g. `validate.py` checks the file's contents (see Validation results).

## Look and feel

- **Layout:** clean engineering style.
  - A toolbar across the top holds the ride buttons and settings.
  - Below it, a hint line (which becomes the ride banner), the track canvas, and the two plots side by side.
  - A side panel on the right holds the point editor, live readouts, energy bar, ride summary and failure list.
- **Labels:** every input and every number on screen carries its unit.
- **Colours:** a light theme in muted neutrals, with red, purple and orange reserved for failures only. The app uses Tkinter's "clam" theme, which draws every widget itself, so it looks the same on macOS, Windows and Linux and stays light when the system is in dark mode.
- **Smooth curves:** the track and plot curves look smooth on high-resolution (Retina) screens. Tk's canvas rounds every point to a whole screen point, so each curve is drawn with its corners placed where the curve passes almost exactly through whole points.
- **Fonts:** the system font, with readouts and summary values in the system's fixed-width font so the digits don't jump around.
- **Messages:** errors and warnings appear in a status line at the bottom of the window, never as Python tracebacks.

## Validation

- **Reference for the expected values:** hand calculations from the formulas in Calculations, shown below.
- **Who runs the cases:** `validate.py` runs every case on the calculation code. Case V1 can also be checked by hand in the app.
- **Tolerance:** values must agree to the precision shown, ±0.005 in the last shown digit.

### V1 — Valley bottom of the Validation track (hand calculation)

- **Track:** the Validation track preset, v0 = 0 mph, at the valley bottom: h0 = 100 ft, h = 20 ft, R = 100 ft, θ = 0°.
- **Speed:** v = √(2 · 32.174 · (100 − 20)) = √5147.84 = **71.75 ft/s = 48.92 mph**
- **g-force:** n = 1 + v² / (g · R) = 1 + 5147.84 / (32.174 · 100) = **2.60 g**
- **Also expected:** R = 100.0 ft.

### V2 — Straight 40° first ramp of the Validation track, at h = 60 ft (hand calculation)

- **Track:** the Validation track preset, v0 = 0 mph. The ramp is straight (κ = 0) and slopes down at θ = −40°.
- **Speed:** v = √(2 · 32.174 · (100 − 60)) = √2573.92 = **50.73 ft/s = 34.59 mph**
- **g-force:** n = cos(40°) + v² · 0 / g = **0.77 g** (0.766 g)
- **Also expected:** R shows "straight".

### V3 — Valley bottom with an initial speed (hand calculation)

- **Track:** the Validation track, with v0 = 30 mph = 44.00 ft/s.
- **Speed:** v² = 44.00² + 2 · 32.174 · 80 = 1936 + 5147.84 = 7083.84 ft²/s², so v = **84.17 ft/s = 57.39 mph**
- **g-force:** n = 1 + 7083.84 / (32.174 · 100) = **3.20 g**

### P1 — Energy conservation (property check)

- **Track:** Gentle hills preset, v0 = 5 mph.
- **Expected:** at every sample, the total head h + v² / (2g) equals h0 + v0² / (2g), within 1×10⁻⁶ ft. The energy bar total is constant.

### P2 — Mirror symmetry (property check)

- **Track:** the Symmetric valley preset, with points (50, 130), (200, 60), (300, 80), (400, 60), (550, 130) ft and v0 = 10 mph. The track is mirror-symmetric about x = 300 ft and passes every failure check.
- **Expected speed:** speed at distance s equals speed at L − s, within 0.01 mph, everywhere on the track.
- **Expected g-force:** g-force at s equals g-force at L − s, within 0.01 g, everywhere more than 2 ft from a control point.
  - At a control point, a Catmull-Rom spline's curvature jumps (the curve is smooth in slope but not in curvature). The 1 ft samples land on different sides of that jump at s and at L − s, so the g-force there is compared only through the maximum g, below.
- **Expected maximum g:** the maximum g in the left half equals the maximum g in the right half within 0.01 g, at mirror positions within 2 ft.

## Validation results

**Run on 2026-12-01** with `python3 validate.py` (macOS, Python 3.15.2, Tk 9.0.4). It uses the same calculation code as the app (`physics.py`).

**Result: 21 of 21 checks pass.**

| Case | Quantity | Expected | App (actual) | Result |
|---|---|---|---|---|
| V1 | Speed at valley bottom | 71.75 ft/s | 71.75 ft/s | PASS |
| V1 | Speed at valley bottom | 48.92 mph | 48.92 mph | PASS |
| V1 | Vertical g-force at valley bottom | 2.60 g | 2.60 g | PASS |
| V1 | Radius of curvature R | 100.0 ft | 100.0 ft | PASS |
| V1 | Speed where the animated car pauses | 48.92 mph | 48.92 mph | PASS |
| V1 | g-force where the animated car pauses | 2.60 g | 2.60 g | PASS |
| V2 | Height at s = 62.23 ft | 60.0 ft | 60.0 ft | PASS |
| V2 | Speed on the ramp | 50.73 ft/s | 50.73 ft/s | PASS |
| V2 | Speed on the ramp | 34.59 mph | 34.59 mph | PASS |
| V2 | Vertical g-force on the ramp | 0.77 g | 0.77 g | PASS |
| V2 | Radius of curvature R | straight | straight | PASS |
| V3 | Speed at valley bottom | 84.17 ft/s | 84.17 ft/s | PASS |
| V3 | Speed at valley bottom | 57.39 mph | 57.39 mph | PASS |
| V3 | Vertical g-force at valley bottom | 3.20 g | 3.20 g | PASS |
| P1 | Max |energy head − 130.84 ft|, all 595 samples | ≤ 1e-6 ft | 2.8e-14 ft | PASS |
| P1 | Same, between samples (every 0.37 ft) | ≤ 1e-6 ft | 2.8e-14 ft | PASS |
| P2 | Max |speed(s) − speed(L − s)|, whole track | ≤ 0.01 mph | 0.0005 mph | PASS |
| P2 | Max |g(s) − g(L − s)|, > 2 ft from control points | ≤ 0.01 g | 0.0002 g | PASS |
| P2 | Max g, left half vs right half | equal within 0.01 g | 3.060 g vs 3.060 g | PASS |
| P2 | Max g positions mirror (s vs L − s) | within 2 ft | 168.0 ft vs 167.2 ft | PASS |
| P2 | Failures on the track | 0 | 0 | PASS |

### Notes

- **Where the small differences come from.** Unrounded, the app gives these values. Each is far inside the ±0.005 tolerance. The tiny gaps come from interpolating height linearly between the 1 ft samples (h = 20.00055 ft at the valley bottom instead of exactly 20 ft).

| Case | Quantity | Hand calculation | App, unrounded |
|---|---|---|---|
| V1 | Speed at valley bottom | 71.74845 ft/s (48.91940 mph) | 71.74820 ft/s (48.91923 mph) |
| V1 | g-force at valley bottom | 2.60000 g | 2.59999 g |
| V2 | Speed on the ramp at h = 60 ft | 50.73382 ft/s (34.59124 mph) | 50.73382 ft/s (34.59124 mph) |
| V2 | g-force on the ramp | 0.76604 g | 0.76604 g |
| V3 | Speed at valley bottom | 84.16555 ft/s (57.38560 mph) | 84.16534 ft/s (57.38546 mph) |
| V3 | g-force at valley bottom | 3.20173 g | 3.20172 g |

- **V1 through the animation.** V1 is also checked the way the app plays it. The `Ride` animation runs at 60 frames per second until the car pauses at the valley bottom (s = 157.87 ft), and the values come from where the car stopped.
- **Same as the web app.** The V1 values match the web app's recorded results to every digit shown there.
- **Re-run after Feature 1 (save and open):** all 21 validation checks still pass with the same values. The new Feature checks pass 10 of 10:
  - Save then open an edited "Too intense" track (off-grid points, 8 failures), and the Validation track: both reopen with the same points, v0, snapping, results and failures.
  - Eight kinds of bad file are rejected with a readable message: not JSON, another app's JSON, a newer format, 3 points, a point below ground, x not increasing, v0 = 75 mph, and text in place of a number.
- **Re-run after Feature 2 (CSV export):** all 21 validation checks still pass with the same values, and the 10 Feature 1 checks still pass. The 9 new Feature 2 checks pass:
  - the byte-order mark and the 9-column header with units
  - one row per sample on the Validation track (286 rows)
  - the valley-bottom row (s = 158 ft) showing 71.75 ft/s, 48.92 mph and 2.60 g
  - a straight-ramp row with R blank and θ = −40.000°
  - "Too intense" stopping at its rollback point (912 of 982 rows)
  - the failure column marking exactly the 337 rows inside failure ranges
  - no "-0" values, and the first row matching the model
- **Checked in the running app.** With the Validation track loaded and Play pressed, the car pauses at the valley bottom. The live readouts show 48.92 mph (71.75 ft/s), 2.60 g, R = 100.0 ft and h = 20.0 ft, the same as the V1 hand calculation.

## Out of scope

- The web app's two optional features: rolling friction and air drag, and the rider comfort report.
- Phone and touch layouts, and the system dark mode.
- 3D rendering, multi-car trains, structural stress analysis.
- Loops, overhangs, or any track where x does not increase.
- Along-track and total g-force; adjustable g-force thresholds.
- SI units; zooming and panning the canvas.
- Printing.

## Build plan

Each step ends in one commit.

1. **Spec.** This file and `AGENTS.md`.
2. **Base port.** `app.py` and `physics.py`, porting the web app's core with every section above except Features 1 and 2. Check that `python app.py` opens cleanly and that every number has a label and unit.
3. **Validation.** `validate.py` runs V1–V3, P1 and P2, and a "Validation results" section is added to this spec with a table of expected vs. actual values. V1 is also checked by hand in the app.
4. **Feature 1.** Save and open, then rerun all validation cases.
5. **Feature 2.** CSV export, then rerun all validation cases.
