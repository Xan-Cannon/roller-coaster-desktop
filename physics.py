"""Roller Coaster Designer: track geometry, physics and failure checks.

No Tkinter here, so this module can be run and tested on its own.
Units: lengths in ft, speeds in ft/s (shown in mph), angles in radians.
Ported from the web app's index.html (spec.md: Calculations).
"""

from __future__ import annotations   # lets "float | None" hints work on Python 3.9

import csv
import json
import math
import os
from dataclasses import dataclass, field

# ---------------------------------------------------------------------------
# World, editor rules and physics constants (spec: Inputs, Calculations)
# ---------------------------------------------------------------------------
WORLD_W = 600.0          # ft
WORLD_H = 250.0          # ft
MIN_POINTS = 4
MAX_POINTS = 20
MIN_GAP = 5.0            # ft between neighbouring points (in x)
SNAP = 5.0               # ft grid for snapping

G = 32.174               # ft/s²
FTS_PER_MPH = 5280 / 3600
V0_MAX_MPH = 60.0
G_MAX = 4.0              # fail if n > +4 g (strict)
G_MIN = -1.0             # fail if n < −1 g (strict)
KINK_KAPPA = 0.1         # fail if |κ| > 0.1 1/ft (R < 10 ft)
STRAIGHT_KAPPA = 1e-4    # |κ| below this shows R as "straight"
MERGE_GAP = 10.0         # ft: same-type failures closer than this form one range
KINK_MARGIN = 10.0       # ft: no g-force checks this close to a kink

V_SLOW = 1.5             # ft/s: below this, step with a = −g sin θ
SUBSTEP = 1 / 240        # s of simulated time per integration step

FAIL_NAMES = {"pos": "Excessive positive g", "neg": "Excessive negative g",
              "kink": "Kink", "rollback": "Rollback"}

# Preset point layouts (ft) and their v0 (mph). "validation" is exact geometry.
PRESETS = {
    "validation": {"label": "Validation track", "v0": 0.0, "pts": None},
    "gentle": {"label": "Gentle hills", "v0": 5.0,
               "pts": [(20, 130), (150, 70), (280, 95), (410, 60), (530, 70), (590, 65)]},
    "intense": {"label": "Too intense", "v0": 5.0,
                "pts": [(20, 200), (100, 20), (150, 20), (210, 140), (250, 140), (310, 40),
                        (380, 40), (390, 60), (400, 40), (470, 40), (540, 215), (590, 215)]},
    "symmetric": {"label": "Symmetric valley", "v0": 10.0,
                  "pts": [(50, 130), (200, 60), (300, 80), (400, 60), (550, 130)]},
}


def to_mph(fts):
    return fts / FTS_PER_MPH


def from_mph(mph):
    return mph * FTS_PER_MPH


def clamp(v, lo, hi):
    return min(hi, max(lo, v))


def round2(v):
    return round(v * 100) / 100


# ---------------------------------------------------------------------------
# Centripetal Catmull-Rom spline (alpha = 0.5), Barry–Goldman form.
# Phantom end points are reflected so the curve reaches the end points.
# ---------------------------------------------------------------------------
def _knot(ti, a, b):
    return ti + math.sqrt(max(math.hypot(b[0] - a[0], b[1] - a[1]), 1e-9))


def _segment(p0, p1, p2, p3):
    t0 = 0.0
    t1 = _knot(t0, p0, p1)
    t2 = _knot(t1, p1, p2)
    t3 = _knot(t2, p2, p3)

    def f(u):
        t = t1 + (t2 - t1) * u

        def lerp(a, b, ta, tb):
            wa, wb = (tb - t) / (tb - ta), (t - ta) / (tb - ta)
            return (wa * a[0] + wb * b[0], wa * a[1] + wb * b[1])

        a1, a2, a3 = lerp(p0, p1, t0, t1), lerp(p1, p2, t1, t2), lerp(p2, p3, t2, t3)
        b1, b2 = lerp(a1, a2, t0, t2), lerp(a2, a3, t1, t3)
        return lerp(b1, b2, t1, t2)

    return f


def spline_pieces(pts):
    n = len(pts)
    first = (2 * pts[0][0] - pts[1][0], 2 * pts[0][1] - pts[1][1])
    last = (2 * pts[n - 1][0] - pts[n - 2][0], 2 * pts[n - 1][1] - pts[n - 2][1])
    e = [first, *pts, last]
    return [_segment(e[i - 1], e[i], e[i + 1], e[i + 2]) for i in range(1, len(e) - 2)]


def _line_piece(a, b):
    return lambda u: (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)


def _arc_piece(cx, cy, r, a0, a1):
    def f(u):
        a = a0 + (a1 - a0) * u
        return (cx + r * math.cos(a), cy + r * math.sin(a))
    return f


@dataclass
class ExactTrack:
    """The Validation track: straight 40° ramp, exact R = 100 ft arc, straight ramp."""
    points: list
    pieces: list
    s_bottom: float
    h0: float = 100.0
    h_bottom: float = 20.0
    R: float = 100.0


def build_validation_track():
    R, cx, bottom, phi = 100.0, 300.0, 20.0, math.radians(40)
    cy = bottom + R
    t1 = (cx - R * math.sin(phi), cy - R * math.cos(phi))
    t2 = (cx + R * math.sin(phi), t1[1])
    start = (t1[0] - (100 - t1[1]) / math.tan(phi), 100.0)
    end = (t2[0] + (80 - t2[1]) / math.tan(phi), 80.0)
    return ExactTrack(
        points=[(round2(x), round2(y)) for x, y in (start, t1, (cx, bottom), t2, end)],
        pieces=[_line_piece(start, t1),
                _arc_piece(cx, cy, R, -math.pi / 2 - phi, -math.pi / 2 + phi),
                _line_piece(t2, end)],
        s_bottom=math.hypot(start[0] - t1[0], start[1] - t1[1]) + R * phi,
    )


def signed_curvature(a, b, c):
    """Curvature of the circle through a, b, c; positive in valleys (concave up)."""
    abx, aby = b[0] - a[0], b[1] - a[1]
    bcx, bcy = c[0] - b[0], c[1] - b[1]
    d = math.hypot(abx, aby) * math.hypot(bcx, bcy) * math.hypot(c[0] - a[0], c[1] - a[1])
    return 0.0 if d < 1e-12 else 2 * (abx * bcy - aby * bcx) / d


# ---------------------------------------------------------------------------
# Model: sample every 1 ft of arc length, then apply the physics
# ---------------------------------------------------------------------------
@dataclass
class Sample:
    s: float
    x: float
    h: float
    theta: float
    kappa: float = 0.0
    x_back: bool = False
    v2: float = 0.0
    v: float = 0.0
    n: float = 0.0


@dataclass
class Failure:
    type: str        # "pos", "neg", "kink", "rollback"
    s0: float
    s1: float
    k0: int
    k1: int
    worst: float | None
    kw: int

    @property
    def name(self):
        return FAIL_NAMES[self.type]

    def label(self):
        """Short label for the worst-point icon on the track."""
        if self.type in ("pos", "neg"):
            return f"{signed(self.worst, 1)} g"
        if self.type == "rollback":
            return "Rollback"
        return f"Kink R = {self.worst:.1f} ft" if math.isfinite(self.worst) else "Kink (x reverses)"

    def detail(self):
        rng = (f"s = {self.s0:.0f} ft" if self.s0 == self.s1
               else f"s = {self.s0:.0f}–{self.s1:.0f} ft")
        if self.type in ("pos", "neg"):
            worst = f"worst {signed(self.worst, 2)} g"
        elif self.type == "kink":
            worst = (f"tightest R = {self.worst:.1f} ft" if math.isfinite(self.worst)
                     else "x reverses")
        else:
            worst = "car can't get over this point"
        return f"{rng} · {worst}"


@dataclass
class Model:
    dense: list            # [(x, y, s)] about every 0.25 ft, for drawing
    samples: list          # [Sample] every 1 ft plus the end
    L: float               # track length (ft)
    h0: float              # starting height (ft)
    v0: float              # initial speed (ft/s)
    failures: list = field(default_factory=list)
    rollback_index: int = -1
    reachable: int = 0     # samples [0, reachable) can be reached
    kv: int = 0            # index of max speed
    kg_max: int = 0        # index of max g
    kg_min: int = 0        # index of min g

    @property
    def head(self):
        """Total energy head h0 + v0²/2g (ft), constant along the track."""
        return self.h0 + self.v0 ** 2 / (2 * G)

    def sample_at(self, s):
        """Track state at any distance s, interpolated between the 1 ft samples.
        Speed comes from energy conservation at the interpolated height."""
        S = self.samples
        s = clamp(s, 0.0, self.L)
        k = min(int(math.floor(s)), len(S) - 2)
        a, b = S[k], S[k + 1]
        t = clamp((s - a.s) / (b.s - a.s), 0.0, 1.0) if b.s > a.s else 0.0
        lerp = lambda p, q: p + (q - p) * t  # noqa: E731
        h = lerp(a.h, b.h)
        theta, kappa = lerp(a.theta, b.theta), lerp(a.kappa, b.kappa)
        v2 = self.v0 ** 2 + 2 * G * (self.h0 - h)
        v2p = max(0.0, v2)
        return Sample(s=s, x=lerp(a.x, b.x), h=h, theta=theta, kappa=kappa,
                      v2=v2, v=math.sqrt(v2p), n=math.cos(theta) + v2p * kappa / G)


def build_model(points, v0_mph, exact=None):
    """Sample the track every 1 ft, compute v and n, and run the failure checks.
    points: [(x, y)] in ft, sorted by increasing x. exact: an ExactTrack or None."""
    pieces = exact.pieces if exact else spline_pieces(points)

    # 1. Dense evaluation of each piece to measure arc length (also used for drawing).
    dense = []   # (x, y, s, piece, u)
    s = 0.0
    for pi, f in enumerate(pieces):
        est, prev = 0.0, f(0)
        for k in range(1, 9):
            q = f(k / 8)
            est += math.hypot(q[0] - prev[0], q[1] - prev[1])
            prev = q
        n = max(32, math.ceil(est * 4))          # about 0.25 ft steps
        for k in range(n + 1):
            u = k / n
            q = f(u)
            if dense:
                lx, ly = dense[-1][0], dense[-1][1]
                s += math.hypot(q[0] - lx, q[1] - ly)
            dense.append((q[0], q[1], s, pi, u))
    L = s

    # 2. Exact curve points every 1 ft of distance along the track (plus the end).
    targets = [float(k) for k in range(int(math.floor(L)) + 1)]
    if L - math.floor(L) > 1e-6:
        targets.append(L)
    P = []
    j = 0
    for t in targets:
        while j < len(dense) - 2 and dense[j + 1][2] < t:
            j += 1
        a = dense[j]
        b = dense[j + 1] if j + 1 < len(dense) else a
        frac = clamp((t - a[2]) / (b[2] - a[2]), 0.0, 1.0) if b[2] > a[2] else 0.0
        P.append(pieces[a[3]](a[4] + (b[4] - a[4]) * frac) if a[3] == b[3] else (a[0], a[1]))

    # 3. Angle θ, signed curvature κ, and x-reversal at each sample.
    N = len(P)
    samples = []
    for k, p in enumerate(P):
        a, c = P[max(0, k - 1)], P[min(N - 1, k + 1)]
        samples.append(Sample(s=targets[k], x=p[0], h=p[1],
                              theta=math.atan2(c[1] - a[1], c[0] - a[0]),
                              x_back=k < N - 1 and P[k + 1][0] - p[0] <= 0))
    for k in range(1, N - 1):
        samples[k].kappa = signed_curvature(P[k - 1], P[k], P[k + 1])
    if N >= 3:
        samples[0].kappa = samples[1].kappa
        samples[-1].kappa = samples[-2].kappa

    # 4. Physics: v² = v0² + 2g(h0 − h);  n = cos θ + v² κ / g
    v0 = from_mph(v0_mph)
    h0 = samples[0].h
    for smp in samples:
        smp.v2 = v0 * v0 + 2 * G * (h0 - smp.h)
        smp.v = math.sqrt(smp.v2) if smp.v2 > 0 else 0.0
        smp.n = math.cos(smp.theta) + smp.v2 * smp.kappa / G

    model = Model(dense=[(d[0], d[1], d[2]) for d in dense], samples=samples, L=L, h0=h0, v0=v0)

    # 5. Failure checks (after the start; strict thresholds; nothing past a rollback).
    rollback = next((k for k in range(1, N) if samples[k].v2 <= 0), -1)
    reachable = N if rollback == -1 else rollback
    failures = []
    open_ranges = {}
    better = {"pos": lambda a, b: a > b, "neg": lambda a, b: a < b, "kink": lambda a, b: a < b}

    def flag(ftype, k, worst):
        r = open_ranges.get(ftype)
        if r and samples[k].s - r.s1 <= MERGE_GAP:
            r.s1, r.k1 = samples[k].s, k
            if better[ftype](worst, r.worst):
                r.worst, r.kw = worst, k
        else:
            r = Failure(ftype, samples[k].s, samples[k].s, k, k, worst, k)
            open_ranges[ftype] = r
            failures.append(r)

    # Kinks first. g-force checks are skipped within KINK_MARGIN of a kink, where the
    # curvature (and so n) is not meaningful and would only add duplicate failures.
    is_kink = [abs(smp.kappa) > KINK_KAPPA or smp.x_back for smp in samples]
    near_kink = [False] * N
    last_kink = -math.inf
    for k in range(N):
        if is_kink[k]:
            last_kink = samples[k].s
        if samples[k].s - last_kink <= KINK_MARGIN:
            near_kink[k] = True
    next_kink = math.inf
    for k in range(N - 1, -1, -1):
        if is_kink[k]:
            next_kink = samples[k].s
        if next_kink - samples[k].s <= KINK_MARGIN:
            near_kink[k] = True
    for k in range(1, reachable):
        smp = samples[k]
        if is_kink[k]:
            flag("kink", k, 1 / abs(smp.kappa) if smp.kappa else math.inf)
            continue
        if near_kink[k]:
            continue
        if smp.n > G_MAX:
            flag("pos", k, smp.n)
        if smp.n < G_MIN:
            flag("neg", k, smp.n)
    if rollback != -1:
        k1 = rollback
        while k1 + 1 < N and samples[k1 + 1].v2 <= 0:
            k1 += 1
        failures.append(Failure("rollback", samples[rollback].s, samples[k1].s,
                                rollback, k1, None, rollback))
    failures.sort(key=lambda f: f.s0)

    # 6. Ride summary over the reachable part of the track.
    kv = kg_max = kg_min = 0
    for k in range(reachable):
        if samples[k].v > samples[kv].v:
            kv = k
        if samples[k].n > samples[kg_max].n:
            kg_max = k
        if samples[k].n < samples[kg_min].n:
            kg_min = k

    model.failures = failures
    model.rollback_index = rollback
    model.reachable = reachable
    model.kv, model.kg_max, model.kg_min = kv, kg_max, kg_min
    return model


# ---------------------------------------------------------------------------
# Ride animation (spec: Calculations → Animation, Rollback during the ride)
# ---------------------------------------------------------------------------
class Ride:
    """The car: position s (ft), signed along-track velocity u (ft/s) and phase.
    Phases: ready, forward, back (rolling back), done, rolledback, stuck."""

    def __init__(self, model):
        self.reset(model)

    def reset(self, model):
        self.model = model
        self.s = 0.0
        self.u = model.v0
        self.playing = False
        self.phase = "ready"
        self.turn_s = None

    def start(self):
        if self.phase in ("done", "rolledback", "stuck"):
            self.reset(self.model)
        if self.phase == "ready":
            self.phase = "forward"
            self.u = self.model.v0
        self.playing = True

    def _stop(self, phase):
        self.playing = False
        self.phase = phase
        self.u = 0.0

    def advance(self, dt, pause_at=None):
        """Advance the car by dt seconds of simulated time. If pause_at (ft) is given,
        the car pauses exactly there the first time it passes it going forward;
        returns True when that happens."""
        m = self.model
        remaining = dt
        while remaining > 1e-9 and self.playing:
            h = min(remaining, SUBSTEP)
            remaining -= h
            p = m.sample_at(self.s)
            if p.v > V_SLOW and self.u != 0:
                self.u = math.copysign(p.v, self.u)          # ds = v · Δt, v from energy
            else:
                self.u += -G * math.sin(p.theta) * h          # near v = 0: a = −g sin θ
                if abs(self.u) < 1e-9 and abs(math.sin(p.theta)) < 1e-9:
                    self._stop("stuck")
                    break
            prev_s = self.s
            self.s += self.u * h

            if (pause_at is not None and self.phase == "forward"
                    and prev_s < pause_at <= self.s):
                self.s = pause_at
                self.playing = False
                return True

            if self.phase == "forward" and self.u < 0:        # turning point: rollback starts
                self.phase = "back"
                self.turn_s = self.s
            elif self.phase == "back" and self.u > 0:         # far end of the swing: stop
                self._stop("rolledback")
                break
            if self.s <= 0 and self.u < 0:                    # rolled back to the start
                self.s = 0.0
                if self.turn_s is None:
                    self.turn_s = 0.0
                self._stop("rolledback")
                break
            if self.s >= m.L:                                 # end of track
                self.s = m.L
                self._stop("done")
                break
        return False


def signed(v, digits):
    """Format with a true minus sign, e.g. −1.30."""
    return f"{v:.{digits}f}".replace("-", "−")


# ---------------------------------------------------------------------------
# Editor rules (spec: Inputs → Point rules)
# ---------------------------------------------------------------------------
def x_limits(points, i):
    lo = points[i - 1][0] + MIN_GAP if i > 0 else 0.0
    hi = points[i + 1][0] - MIN_GAP if i < len(points) - 1 else WORLD_W
    return lo, hi


def snap_value(v):
    return round(v / SNAP) * SNAP


def constrain_drag(points, i, x, y, snap):
    """Snap (if on), then clamp to the point rules."""
    lo, hi = x_limits(points, i)
    if snap:
        x, y = snap_value(x), snap_value(y)
        grid_lo = math.ceil(lo / SNAP - 1e-9) * SNAP
        grid_hi = math.floor(hi / SNAP + 1e-9) * SNAP
        if grid_lo <= grid_hi:
            x = clamp(x, grid_lo, grid_hi)
    return round2(clamp(x, lo, hi)), round2(clamp(y, 0.0, WORLD_H))


def check_typed_point(points, i, x, y):
    """Typed values are exact (no snapping). Returns an error message or None."""
    lo, hi = x_limits(points, i)
    if not (0 <= y <= WORLD_H):
        return f"y must be between 0 and {WORLD_H:.0f} ft."
    if not (lo <= x <= hi):
        return (f"x must be between {lo:.2f} and {hi:.2f} ft "
                f"(inside 0–{WORLD_W:.0f} ft and at least {MIN_GAP:.0f} ft from its neighbours).")
    return None


def insert_point(points, x, y, snap):
    """Returns (new_points, index) or (None, message)."""
    if len(points) >= MAX_POINTS:
        return None, f"Can't add: maximum is {MAX_POINTS} points."
    if snap:
        x, y = snap_value(x), snap_value(y)
    x, y = round2(clamp(x, 0, WORLD_W)), round2(clamp(y, 0, WORLD_H))
    idx = next((k for k, p in enumerate(points) if p[0] > x), len(points))
    prev = points[idx - 1] if idx > 0 else None
    nxt = points[idx] if idx < len(points) else None
    if (prev and x - prev[0] < MIN_GAP) or (nxt and nxt[0] - x < MIN_GAP):
        return None, f"Can't add: points must be at least {MIN_GAP:.0f} ft apart in x."
    return points[:idx] + [(x, y)] + points[idx:], idx


# ---------------------------------------------------------------------------
# Feature 1: saving and opening track designs (.coaster files, JSON text)
# (spec: New desktop features → Feature 1)
# ---------------------------------------------------------------------------
FILE_APP = "Roller Coaster Designer"
FILE_VERSION = 1
FILE_EXT = ".coaster"


class DesignFileError(Exception):
    """A design file that can't be used. The message is meant for the user."""


def design_to_dict(points, v0_mph, snap, validation_track):
    return {
        "app": FILE_APP,
        "format_version": FILE_VERSION,
        "units": {"length": "ft", "speed": "mph"},
        "validation_track": bool(validation_track),
        "v0_mph": v0_mph,
        "snap_to_grid": bool(snap),
        "points": [[x, y] for x, y in points],
    }


def _number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def design_from_dict(d):
    """Check a loaded design against the app's rules. Returns a dict with points,
    v0_mph, snap and validation_track, or raises DesignFileError."""
    if not isinstance(d, dict) or d.get("app") != FILE_APP:
        raise DesignFileError("This file isn't a Roller Coaster Designer design.")
    ver = d.get("format_version")
    if not isinstance(ver, int) or isinstance(ver, bool) or ver < 1:
        raise DesignFileError("The file has no valid format version.")
    if ver > FILE_VERSION:
        raise DesignFileError(f"The file was made by a newer version of the app (format {ver}); "
                              f"this version reads format {FILE_VERSION}.")

    v0 = d.get("v0_mph")
    if not _number(v0) or not (0 <= v0 <= V0_MAX_MPH):
        raise DesignFileError(f"Initial speed v0 must be a number from 0 to {V0_MAX_MPH:.0f} mph.")
    snap = d.get("snap_to_grid", True)
    exact = d.get("validation_track", False)
    if not isinstance(snap, bool) or not isinstance(exact, bool):
        raise DesignFileError("The snap_to_grid and validation_track settings must be true or false.")

    if exact:   # the exact-geometry track is rebuilt, not read from the points
        return {"points": list(build_validation_track().points), "v0_mph": float(v0),
                "snap": snap, "validation_track": True}

    raw = d.get("points")
    if not isinstance(raw, list) or not all(
            isinstance(p, list) and len(p) == 2 and _number(p[0]) and _number(p[1]) for p in raw):
        raise DesignFileError("The control points must be a list of [x, y] pairs of numbers (ft).")
    pts = [(float(x), float(y)) for x, y in raw]
    if not (MIN_POINTS <= len(pts) <= MAX_POINTS):
        raise DesignFileError(f"A track needs {MIN_POINTS} to {MAX_POINTS} control points; "
                              f"the file has {len(pts)}.")
    for i, (x, y) in enumerate(pts, start=1):
        if not (0 <= x <= WORLD_W and 0 <= y <= WORLD_H):
            raise DesignFileError(f"Point {i} ({x:g}, {y:g}) ft is outside the 0–{WORLD_W:.0f} ft by "
                                  f"0–{WORLD_H:.0f} ft track area.")
    for i in range(1, len(pts)):
        if pts[i][0] - pts[i - 1][0] < MIN_GAP - 1e-9:
            raise DesignFileError(f"Points {i} and {i + 1} must be at least {MIN_GAP:.0f} ft apart in x, "
                                  "with x increasing from left to right.")
    return {"points": pts, "v0_mph": float(v0), "snap": snap, "validation_track": False}


def save_design(path, points, v0_mph, snap, validation_track):
    """Write the design as JSON text. Written to a temporary file first, so a failed
    save never leaves a half-written design behind. OSError is passed to the caller."""
    d = design_to_dict(points, v0_mph, snap, validation_track)
    pts = d.pop("points")
    text = json.dumps(d, indent=2)[:-2]          # drop the closing "\n}" and add the points,
    text += ',\n  "points": [\n' + ",\n".join(   # one [x, y] pair per line so the file reads well
        f"    [{json.dumps(x)}, {json.dumps(y)}]" for x, y in pts) + "\n  ]\n}"
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text + "\n")
    os.replace(tmp, path)


def open_design(path):
    """Read and check a design file. Raises DesignFileError with a readable message."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except OSError as e:
        raise DesignFileError(f"The file couldn't be read ({e.strerror or e}).") from e
    except (UnicodeDecodeError, json.JSONDecodeError) as e:
        raise DesignFileError("This file isn't a Roller Coaster Designer design "
                              "(it isn't readable JSON text).") from e
    return design_from_dict(data)


# ---------------------------------------------------------------------------
# Feature 2: export ride data to CSV (spec: New desktop features → Feature 2)
# ---------------------------------------------------------------------------
CSV_HEADER = ["s (ft)", "x (ft)", "h (ft)", "θ (deg)", "R (ft)",
              "v (ft/s)", "v (mph)", "n (g)", "failure"]


def _fmt(v, digits):
    """Fixed decimals, never "-0.000"."""
    text = f"{v:.{digits}f}"
    return text[1:] if text.startswith("-") and float(text) == 0 else text


def results_rows(model):
    """One row per 1 ft sample over the reachable track (no rows past a rollback
    point), as strings ready for the CSV file. R is blank on straight track; the
    failure column names any failure range the sample is in."""
    rows = []
    for k in range(model.reachable):
        smp = model.samples[k]
        fails = "; ".join(f.name for f in model.failures if f.k0 <= k <= f.k1)
        r = "" if abs(smp.kappa) < STRAIGHT_KAPPA else _fmt(1 / abs(smp.kappa), 2)
        rows.append([_fmt(smp.s, 3), _fmt(smp.x, 3), _fmt(smp.h, 3), _fmt(math.degrees(smp.theta), 3), r,
                     _fmt(smp.v, 3), _fmt(to_mph(smp.v), 3), _fmt(smp.n, 4), fails])
    return rows


def write_results_csv(path, model):
    """Write the ride data. UTF-8 with a byte-order mark so Excel reads θ and the
    units correctly. Written to a temporary file first, then renamed. Returns the
    number of data rows. OSError is passed to the caller."""
    rows = results_rows(model)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(CSV_HEADER)
        w.writerows(rows)
    os.replace(tmp, path)
    return len(rows)
