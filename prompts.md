# Prompt Log

## Entry 1

**Prompt:**
1st step go (Set up the project folder, a git repository, and AGENTS.md with the prompt-logging instruction, for a Tkinter desktop port of the Roller Coaster Designer web app.)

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
https://github.com/xancannon/roller-coaster-desktop.git (Use this repository, write spec.md, and make Commit 1.)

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
