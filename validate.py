"""Run every validation case in spec.md (Validation) and print expected vs. actual.

    python validate.py              plain-text table
    python validate.py --markdown   the same table in Markdown (for spec.md)

After the validation cases it also checks the desktop features (F1: save and open,
F2: CSV export).

Uses the same calculation code as the app (physics.py). Exits with status 1 if any
check fails.
"""

import csv
import json
import math
import os
import sys
import tempfile

import physics as P

G = P.G
rows = []   # (case, quantity, expected text, actual text, passed)


def check(case, quantity, expected, actual, tol, digits, unit=""):
    ok = abs(actual - expected) <= tol
    u = f" {unit}" if unit else ""
    rows.append((case, quantity, f"{expected:.{digits}f}{u}", f"{actual:.{digits}f}{u}", ok))


def check_true(case, quantity, expected_text, actual_text, ok):
    rows.append((case, quantity, expected_text, actual_text, ok))


def valley_bottom(v0_mph):
    ex = P.build_validation_track()
    m = P.build_model(ex.points, v0_mph, ex)
    return ex, m, m.sample_at(ex.s_bottom)


# ---------------------------------------------------------------------------
# V1: valley bottom of the Validation track, v0 = 0 (hand calculation)
#   v = sqrt(2 g (100 − 20)),  n = 1 + v² / (g R)
# ---------------------------------------------------------------------------
v_hand = math.sqrt(2 * G * (100 - 20))
n_hand = 1 + v_hand ** 2 / (G * 100)
ex, m, b = valley_bottom(0)
check("V1", "Speed at valley bottom", v_hand, b.v, 0.005, 2, "ft/s")
check("V1", "Speed at valley bottom", P.to_mph(v_hand), P.to_mph(b.v), 0.005, 2, "mph")
check("V1", "Vertical g-force at valley bottom", n_hand, b.n, 0.005, 2, "g")
check("V1", "Radius of curvature R", 100.0, 1 / abs(b.kappa), 0.05, 1, "ft")

# The same case through the ride animation, as the app plays it: the car pauses
# exactly at the valley bottom and the readouts come from where the car stopped.
ride = P.Ride(m)
ride.start()
for _ in range(100000):
    if ride.advance(1 / 60, pause_at=ex.s_bottom) or not ride.playing:
        break
car = m.sample_at(ride.s)
check("V1", "Speed where the animated car pauses", P.to_mph(v_hand), P.to_mph(car.v), 0.005, 2, "mph")
check("V1", "g-force where the animated car pauses", n_hand, car.n, 0.005, 2, "g")

# ---------------------------------------------------------------------------
# V2: straight 40° first ramp at h = 60 ft, v0 = 0 (hand calculation)
#   v = sqrt(2 g (100 − 60)),  n = cos 40°  (κ = 0 on a straight ramp)
# ---------------------------------------------------------------------------
s60 = (100 - 60) / math.sin(math.radians(40))          # distance down the ramp to h = 60 ft
r = m.sample_at(s60)
v_hand = math.sqrt(2 * G * (100 - 60))
check("V2", "Height at s = 62.23 ft", 60.0, r.h, 0.05, 1, "ft")
check("V2", "Speed on the ramp", v_hand, r.v, 0.005, 2, "ft/s")
check("V2", "Speed on the ramp", P.to_mph(v_hand), P.to_mph(r.v), 0.005, 2, "mph")
check("V2", "Vertical g-force on the ramp", math.cos(math.radians(40)), r.n, 0.005, 2, "g")
check_true("V2", "Radius of curvature R", "straight",
           "straight" if abs(r.kappa) < P.STRAIGHT_KAPPA else f"{1 / abs(r.kappa):.1f} ft",
           abs(r.kappa) < P.STRAIGHT_KAPPA)

# ---------------------------------------------------------------------------
# V3: valley bottom with v0 = 30 mph = 44 ft/s (hand calculation)
#   v² = 44² + 2 g · 80,  n = 1 + v² / (g R)
# ---------------------------------------------------------------------------
v2_hand = 44.0 ** 2 + 2 * G * 80
ex, m3, b3 = valley_bottom(30)
check("V3", "Speed at valley bottom", math.sqrt(v2_hand), b3.v, 0.005, 2, "ft/s")
check("V3", "Speed at valley bottom", P.to_mph(math.sqrt(v2_hand)), P.to_mph(b3.v), 0.005, 2, "mph")
check("V3", "Vertical g-force at valley bottom", 1 + v2_hand / (G * 100), b3.n, 0.005, 2, "g")

# ---------------------------------------------------------------------------
# P1: energy conservation on Gentle hills, v0 = 5 mph (property check)
#   h + v²/2g must equal h0 + v0²/2g at every sample and between samples.
# ---------------------------------------------------------------------------
pr = P.PRESETS["gentle"]
mg = P.build_model(pr["pts"], pr["v0"])
head = mg.head
worst = max(abs(s.h + s.v ** 2 / (2 * G) - head) for s in mg.samples)
check_true("P1", f"Max |energy head − {head:.2f} ft|, all {len(mg.samples)} samples",
           "≤ 1e-6 ft", f"{worst:.1e} ft", worst <= 1e-6)
worst_i = max(abs(p.h + p.v ** 2 / (2 * G) - head)
              for p in (mg.sample_at(k * 0.37) for k in range(int(mg.L / 0.37) + 1)))
check_true("P1", "Same, between samples (every 0.37 ft)", "≤ 1e-6 ft", f"{worst_i:.1e} ft", worst_i <= 1e-6)

# ---------------------------------------------------------------------------
# P2: mirror symmetry on Symmetric valley, v0 = 10 mph (property check)
# ---------------------------------------------------------------------------
pr = P.PRESETS["symmetric"]
ms = P.build_model(pr["pts"], pr["v0"])
L = ms.L
# Distance along the track of each control point (the dense curve passes through them).
knots = [min(ms.dense, key=lambda d: (d[0] - x) ** 2 + (d[1] - y) ** 2)[2] for x, y in pr["pts"]]
dv = max(abs(P.to_mph(ms.sample_at(s.s).v) - P.to_mph(ms.sample_at(L - s.s).v)) for s in ms.samples)
away = [s.s for s in ms.samples
        if min(abs(s.s - k) for k in knots) > 2 and min(abs(L - s.s - k) for k in knots) > 2]
dn = max(abs(ms.sample_at(s).n - ms.sample_at(L - s).n) for s in away)
left = max((s for s in ms.samples if s.s < L / 2), key=lambda s: s.n)
right = max((s for s in ms.samples if s.s > L / 2), key=lambda s: s.n)
check_true("P2", "Max |speed(s) − speed(L − s)|, whole track", "≤ 0.01 mph", f"{dv:.4f} mph", dv <= 0.01)
check_true("P2", "Max |g(s) − g(L − s)|, > 2 ft from control points", "≤ 0.01 g", f"{dn:.4f} g", dn <= 0.01)
check_true("P2", "Max g, left half vs right half", "equal within 0.01 g",
           f"{left.n:.3f} g vs {right.n:.3f} g", abs(left.n - right.n) <= 0.01)
mirror = abs(left.s - (L - right.s))
check_true("P2", "Max g positions mirror (s vs L − s)", "within 2 ft",
           f"{left.s:.1f} ft vs {L - right.s:.1f} ft", mirror <= 2)
check_true("P2", "Failures on the track", "0", str(len(ms.failures)), not ms.failures)


# ---------------------------------------------------------------------------
# F1: save and open track designs (spec: New desktop features → Feature 1)
# Saving, then opening the file again, must give the same points, v0, results
# and failures. Bad files must be rejected with a readable message.
# ---------------------------------------------------------------------------
def signature(m):
    S = m.samples
    return (round(m.L, 9), len(S), round(S[m.kv].v, 9), round(S[m.kg_max].n, 9),
            round(S[m.kg_min].n, 9), [(f.type, f.k0, f.k1) for f in m.failures])


tmpdir = tempfile.mkdtemp(prefix="coaster_check_")
f_rows = []
# Round trips: an edited "Too intense" track (off-grid values, failures) and the exact Validation track.
edited = [(x + 0.37, y + 0.25) for x, y in P.PRESETS["intense"]["pts"]]
for label, pts, v0, snap, exact in [("edited Too intense, v0 = 12.5 mph", edited, 12.5, False, None),
                                    ("Validation track, v0 = 0 mph", None, 0.0, True,
                                     P.build_validation_track())]:
    pts = pts if pts is not None else exact.points
    before = P.build_model(pts, v0, exact)
    path = os.path.join(tmpdir, "design.coaster")
    P.save_design(path, pts, v0, snap, exact is not None)
    d = P.open_design(path)
    ex2 = P.build_validation_track() if d["validation_track"] else None
    after = P.build_model(d["points"], d["v0_mph"], ex2)
    same = (d["points"] == list(pts) and d["v0_mph"] == v0 and d["snap"] == snap
            and d["validation_track"] == (exact is not None) and signature(before) == signature(after))
    f_rows.append(("F1", f"Save then open: {label}", "same points, v0, results, failures",
                   f"same ({len(before.failures)} failures)" if same else "DIFFERENT", same))

good = P.design_to_dict(P.PRESETS["gentle"]["pts"], 5, True, False)
bad_cases = [
    ("not JSON", "this is not a design"),
    ("another app's JSON", json.dumps({"app": "Something else", "points": []})),
    ("newer format", json.dumps({**good, "format_version": 99})),
    ("3 points", json.dumps({**good, "points": good["points"][:3]})),
    ("point below ground", json.dumps({**good, "points": [[20, 130], [150, -5], [280, 95], [410, 60]]})),
    ("x not increasing", json.dumps({**good, "points": [[20, 130], [150, 70], [140, 95], [410, 60]]})),
    ("v0 = 75 mph", json.dumps({**good, "v0_mph": 75})),
    ("text in a point", json.dumps({**good, "points": [[20, 130], [150, "70"], [280, 95], [410, 60]]})),
]
for label, text in bad_cases:
    path = os.path.join(tmpdir, "bad.coaster")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    try:
        P.open_design(path)
        f_rows.append(("F1", f"Reject bad file: {label}", "readable error", "opened (no error)", False))
    except P.DesignFileError as e:
        f_rows.append(("F1", f"Reject bad file: {label}", "readable error", f"“{str(e)[:48]}…”"
                       if len(str(e)) > 48 else f"“{e}”", True))
for fn in os.listdir(tmpdir):
    os.remove(os.path.join(tmpdir, fn))
os.rmdir(tmpdir)


# ---------------------------------------------------------------------------
# F2: export ride data to CSV (spec: New desktop features → Feature 2)
# ---------------------------------------------------------------------------
def export_and_read(model):
    d = tempfile.mkdtemp(prefix="coaster_csv_")
    path = os.path.join(d, "ride.csv")
    n = P.write_results_csv(path, model)
    raw = open(path, "rb").read()
    with open(path, encoding="utf-8-sig", newline="") as fh:
        table = list(csv.reader(fh))
    os.remove(path)
    os.rmdir(d)
    return n, raw, table


ex = P.build_validation_track()
mv = P.build_model(ex.points, 0, ex)
n, raw, table = export_and_read(mv)
header, data = table[0], table[1:]
f_rows.append(("F2", "File starts with a UTF-8 byte-order mark (for Excel)", "yes",
               "yes" if raw.startswith(b"\xef\xbb\xbf") else "no", raw.startswith(b"\xef\xbb\xbf")))
f_rows.append(("F2", "Header row: 9 columns with units", "s (ft) … n (g), failure",
               f"{header[0]} … {header[7]}, {header[8]} ({len(header)} columns)", header == P.CSV_HEADER))
f_rows.append(("F2", "Rows, Validation track (one per 1 ft sample)", str(len(mv.samples)), str(len(data)),
               len(data) == len(mv.samples) == n))
bottom = min(data, key=lambda r: abs(float(r[0]) - ex.s_bottom))
got = f"{float(bottom[5]):.2f} ft/s, {float(bottom[6]):.2f} mph, {float(bottom[7]):.2f} g"
f_rows.append(("F2", f"Valley-bottom row (s = {bottom[0]} ft)", "71.75 ft/s, 48.92 mph, 2.60 g", got,
               got == "71.75 ft/s, 48.92 mph, 2.60 g"))
ramp = min(data, key=lambda r: abs(float(r[0]) - s60))
f_rows.append(("F2", f"Straight-ramp row (s = {ramp[0]} ft): R blank, θ = −40°", "R blank, −40.000",
               f"R {'blank' if ramp[4] == '' else ramp[4]}, {ramp[3]}", ramp[4] == "" and ramp[3] == "-40.000"))

pr = P.PRESETS["intense"]
mi = P.build_model(pr["pts"], pr["v0"])
n, raw, table = export_and_read(mi)
data = table[1:]
expected_fail_rows = sum(any(f.k0 <= k <= f.k1 for f in mi.failures) for k in range(mi.reachable))
got_fail_rows = sum(1 for r in data if r[8])
f_rows.append(("F2", "Rows, Too intense (stops at the rollback point)",
               f"{mi.reachable} of {len(mi.samples)}", f"{len(data)} of {len(mi.samples)}",
               len(data) == mi.reachable < len(mi.samples)))
f_rows.append(("F2", "Rows marked with a failure, Too intense", str(expected_fail_rows), str(got_fail_rows),
               got_fail_rows == expected_fail_rows))
neg_zero = sum(1 for r in data for c in r[:8] if c.startswith("-") and float(c) == 0)
f_rows.append(("F2", "Cells written as \"-0\"", "0", str(neg_zero), neg_zero == 0))
first = data[0]
f_rows.append(("F2", "First row matches the model (s, h, v)",
               f"0.000, {mi.samples[0].h:.3f}, {mi.samples[0].v:.3f}", f"{first[0]}, {first[2]}, {first[5]}",
               first[0] == "0.000" and float(first[2]) == round(mi.samples[0].h, 3)
               and float(first[5]) == round(mi.samples[0].v, 3)))


# ---------------------------------------------------------------------------
def print_table(title, table):
    if "--markdown" in sys.argv:
        print(f"**{title}**\n")
        print("| Case | Quantity | Expected | App (actual) | Result |")
        print("|---|---|---|---|---|")
        for c, q, e, a, ok in table:
            print(f"| {c} | {q} | {e} | {a} | {'PASS' if ok else '**FAIL**'} |")
    else:
        print(title)
        w = max(len(r[1]) for r in table)
        we = max(len(r[2]) for r in table)
        wa = max(len(r[3]) for r in table)
        print(f"{'Case':<5} {'Quantity':<{w}}  {'Expected':>{we}}  {'App (actual)':>{wa}}  Result")
        for c, q, e, a, ok in table:
            print(f"{c:<5} {q:<{w}}  {e:>{we}}  {a:>{wa}}  {'PASS' if ok else 'FAIL'}")
    passed = sum(r[4] for r in table)
    print(f"\n{passed} of {len(table)} checks passed.\n")
    return passed == len(table)


def main():
    ok = print_table("Validation cases (spec: Validation)", rows)
    ok = print_table("Feature checks", f_rows) and ok
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
