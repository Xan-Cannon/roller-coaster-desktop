"""Run every validation case in spec.md (Validation) and print expected vs. actual.

    python validate.py              plain-text table
    python validate.py --markdown   the same table in Markdown (for spec.md)

Uses the same calculation code as the app (physics.py). Exits with status 1 if any
check fails.
"""

import math
import sys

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
def main():
    passed = sum(r[4] for r in rows)
    if "--markdown" in sys.argv:
        print("| Case | Quantity | Expected | App (actual) | Result |")
        print("|---|---|---|---|---|")
        for c, q, e, a, ok in rows:
            print(f"| {c} | {q} | {e} | {a} | {'PASS' if ok else '**FAIL**'} |")
    else:
        w = max(len(r[1]) for r in rows)
        print(f"{'Case':<5} {'Quantity':<{w}}  {'Expected':>22}  {'App (actual)':>22}  Result")
        for c, q, e, a, ok in rows:
            print(f"{c:<5} {q:<{w}}  {e:>22}  {a:>22}  {'PASS' if ok else 'FAIL'}")
    print(f"\n{passed} of {len(rows)} checks passed.")
    return 0 if passed == len(rows) else 1


if __name__ == "__main__":
    sys.exit(main())
