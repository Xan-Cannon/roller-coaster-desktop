# Roller Coaster Designer (Desktop)

A Python desktop app for designing a 2D roller coaster track and riding it. Drag the track's control points, press Play, and watch the car ride while the app shows:

- speed, from energy conservation
- vertical g-force, from the track's curvature
- PASS/FAIL checks for rollback, more than +4 g, less than −1 g, and kinks

You can also save and open track designs (`.coaster` files) and export the ride data to a CSV file for Excel.

## What to install

**Python 3.10 or newer, with Tkinter.** Nothing else: the app uses only Python's standard library, so there is **no `pip install` step**.

| System | What to do |
|---|---|
| **macOS** | Install Python from [python.org/downloads](https://www.python.org/downloads/). Its installer includes a working Tkinter. ⚠️ Don't use Apple's built-in `/usr/bin/python3` (Python 3.9 from the Xcode Command Line Tools): its old Tk 8.5 freezes when a window opens, even for a one-line test window. |
| **macOS with Homebrew Python** | Also run `brew install python-tk`. |
| **Windows** | Install Python from [python.org/downloads](https://www.python.org/downloads/). Leave "tcl/tk and IDLE" checked in the installer (it is on by default). |
| **Linux** | Install your distribution's Tkinter package, for example `sudo apt install python3-tk` (Debian/Ubuntu) or `sudo dnf install python3-tkinter` (Fedora). |

**To check that Tkinter works,** run this. A small window should open, and you can close it.

```
python3 -m tkinter
```

On Windows, use `python` or `py` in place of `python3`.

## Start the app

Open a terminal in this folder (the one that contains `app.py`) and run:

```
python app.py
```

If `python` isn't found (common on macOS and Linux), use:

```
python3 app.py
```

The window opens with the Validation track loaded.

## Run the validation cases

```
python validate.py
```

This runs every validation case in `spec.md`: 3 hand-calculated cases and 2 property checks. It also runs the checks for the two desktop features, and prints expected vs. actual values with PASS/FAIL for each. It needs no window, and it exits with status 0 when everything passes. Add `--markdown` to print the tables in Markdown.

## Using the app

| To | Do this |
|---|---|
| Move a control point | Drag it (snaps to a 5 ft grid unless **Snap to 5 ft grid** is off) |
| Add a point | Double-click empty space on the track |
| Delete a point | Right-click it (on a Mac, Control-click also works) |
| Type exact coordinates | Click a point, type x and y (ft) under **Selected point**, press Enter |
| Ride | **Play**, **Pause**, **Reset**, with the playback speed in the toolbar |
| Change the starting speed | Type v0 (0–60 mph) in the toolbar |
| Load an example | Choose from **Preset**: Validation track, Gentle hills, Too intense, Symmetric valley |
| See where a failure is | Select its row in the **Failures** table |
| Save or open a design | **File → Save** (Cmd/Ctrl+S), **Save As…**, **Open…** (Cmd/Ctrl+O) |
| Export the ride data | **Export CSV…** under the plots, or **File → Export Ride Data (CSV)…** (Cmd/Ctrl+E) |

**Checking validation case V1 by hand:** load the Validation track and press Play. The car pauses at the valley bottom, and the readouts show 48.92 mph (71.75 ft/s), 2.60 g and R = 100.0 ft, matching the hand calculation in `spec.md`.

## Files

| File | What it is |
|---|---|
| `app.py` | The Tkinter window. Start the app with this file. |
| `physics.py` | Track geometry, physics, failure checks, presets, and the save/open and CSV code. It has no Tkinter, so it can be tested on its own. |
| `validate.py` | Runs the validation cases and the feature checks. |
| `spec.md` | What the app does, including the validation cases and their results. |
| `prompts.md` | Log of every request made to the AI coding agent while building the app. |
| `AGENTS.md`, `CLAUDE.md` | Standing instructions for the AI coding agent. |

## Troubleshooting

- **`ModuleNotFoundError: No module named 'tkinter'`:** this Python was installed without Tkinter. See "What to install" above.
- **On a Mac, the window never appears or the app freezes:** you are probably running Apple's built-in Python 3.9. Install Python from python.org and run the app with its `python3`. To see which Python you have, run `python3 --version`.
