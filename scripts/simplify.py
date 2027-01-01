# /// script
# requires-python = ">=3.11"
# ///
"""Simplification cases, by methods independent of Geodessa's.

    uv run scripts/simplify.py

Writes src/simplify-cases.temper.md: lines and rings, each with a
tolerance and the positions Douglas and Peucker's algorithm keeps, for
three edge models:

- planar: distances in degrees in the longitude and latitude plane,
  in exact rational arithmetic.
- geodesic, on a sphere: distances in meters from a point to a great
  circle arc, by vector algebra: to the foot of the perpendicular when
  it's on the arc, and otherwise to the nearer end.
- rhumb, on a sphere: distances in meters from a point to a rhumb
  line, along the great circle, found by minimizing over the line
  itself, straight in Mercator coordinates (longitude unrolled,
  isometric latitude): sampled, then narrowed by golden section.

A line keeps its ends; a ring keeps its first vertex and the one
farthest from it (by distance along the ground, or in the plane for
planar edges), and a third, the farthest from the chords, if those
two are all. Between kept positions, the one farthest from the edge
joining them is kept, first on ties, if it's farther than the
tolerance, and so on. Cases where a decision is too close to call in
floating point (a distance near the tolerance, or two candidates near
each other) are left out.
"""

import math
import random
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "src/simplify-cases.temper.md"
RADIUS = 6371008.8


def ang_diff(x, y):
    """y - x in degrees, reduced to (-180, 180]."""
    d = math.remainder(y - x, 360.0)
    return 180.0 if d == -180.0 else d


def start_lon(x):
    r = math.remainder(x, 360.0)
    return -180.0 if r == 180.0 else r


# Planar, exact: squared distances as Fractions.


def planar_point(a, b):
    (ay, ax), (by, bx) = a, b
    return (Fraction(bx) - Fraction(ax)) ** 2 + (Fraction(by) - Fraction(ay)) ** 2


def planar_segment(a, b, p):
    ay, ax = map(Fraction, a)
    by, bx = map(Fraction, b)
    py, px = map(Fraction, p)
    dx, dy = bx - ax, by - ay
    t = (px - ax) * dx + (py - ay) * dy
    len2 = dx * dx + dy * dy
    if len2 == 0 or t <= 0:
        return (px - ax) ** 2 + (py - ay) ** 2
    if t >= len2:
        return (px - bx) ** 2 + (py - by) ** 2
    cross = dx * (py - ay) - dy * (px - ax)
    return cross * cross / len2


# The sphere.


def vec(lat, lon):
    p, l = math.radians(lat), math.radians(lon)
    return (math.cos(p) * math.cos(l), math.cos(p) * math.sin(l), math.sin(p))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def norm(a):
    return math.sqrt(dot(a, a))


def angle(u, v):
    return math.atan2(norm(cross(u, v)), dot(u, v))


def sphere_point(a, b):
    return RADIUS * angle(vec(*a), vec(*b))


def great_circle_segment(a, b, p):
    va, vb, vp = vec(*a), vec(*b), vec(*p)
    n = cross(va, vb)
    if norm(n) < 1e-15:
        return RADIUS * angle(vp, va)
    n = tuple(x / norm(n) for x in n)
    s = dot(vp, n)
    f = tuple(vp[i] - s * n[i] for i in range(3))
    # The foot is on the arc when it's past a going toward b, and
    # short of b.
    if dot(cross(va, f), n) >= 0 and dot(cross(f, vb), n) >= 0:
        return RADIUS * math.atan2(abs(s), norm(f))
    return RADIUS * min(angle(vp, va), angle(vp, vb))


def psi(lat):
    return math.asinh(math.tan(math.radians(lat)))


def lat_of_psi(y):
    return math.degrees(math.atan(math.sinh(y)))


def rhumb_segment(a, b, p):
    ya, yb = psi(a[0]), psi(b[0])
    dl = ang_diff(a[1], b[1])
    vp = vec(*p)

    def at(t):
        return angle(vec(lat_of_psi(ya + (yb - ya) * t), a[1] + dl * t), vp)

    k = 256
    best = min(range(k + 1), key=lambda i: at(i / k))
    lo, hi = max(0, best - 1) / k, min(k, best + 1) / k
    g = (math.sqrt(5) - 1) / 2
    x1, x2 = hi - g * (hi - lo), lo + g * (hi - lo)
    f1, f2 = at(x1), at(x2)
    for _ in range(200):
        if hi - lo < 1e-15:
            break
        if f1 <= f2:
            hi, x2, f2 = x2, x1, f1
            x1 = hi - g * (hi - lo)
            f1 = at(x1)
        else:
            lo, x1, f1 = x1, x2, f2
            x2 = lo + g * (hi - lo)
            f2 = at(x2)
    return RADIUS * min(at(0.0), at(1.0), f1, f2)


class Ambiguous(Exception):
    pass


class Measure:
    def __init__(self, model):
        self.model = model
        self.exact = model == "planar"

    def point(self, a, b):
        return planar_point(a, b) if self.exact else sphere_point(a, b)

    def segment(self, a, b, p):
        if self.exact:
            return planar_segment(a, b, p)
        if self.model == "geodesic":
            return great_circle_segment(a, b, p)
        return rhumb_segment(a, b, p)

    def close(self, x, y):
        """Whether two distances (squared, for planar) are too near to
        tell apart in floating point."""
        if self.exact:
            return abs(x - y) <= Fraction(1, 10**9) * max(x, y)
        return abs(x - y) <= 1e-6 + 1e-9 * max(x, y)

    def over(self, d, tol):
        """Whether d is past the tolerance, or Ambiguous if too near."""
        t = Fraction(tol) ** 2 if self.exact else tol
        if self.close(d, t):
            raise Ambiguous
        return d > t


def farthest(m, candidates, dist):
    """The first index of the largest distance, and that distance; raises
    Ambiguous when the runner-up is too near."""
    best, bd = None, None
    for i in candidates:
        d = dist(i)
        if bd is None or d > bd:
            best, bd = i, d
    for i in candidates:
        if i != best and m.close(dist(i), bd):
            raise Ambiguous
    return best, bd


def douglas_peucker(m, pts, lo, hi, tol, keep):
    """Positions between lo and hi (hi taken modulo len(pts)) to keep."""
    stack = [(lo, hi)]
    while stack:
        lo, hi = stack.pop()
        if hi - lo < 2:
            continue
        a, b = pts[lo], pts[hi % len(pts)]
        i, d = farthest(m, range(lo + 1, hi), lambda j: m.segment(a, b, pts[j]))
        if m.over(d, tol):
            keep.add(i)
            stack.append((lo, i))
            stack.append((i, hi))


def simplify(model, pts, ring, tol):
    m = Measure(model)
    n = len(pts)
    if not ring:
        keep = {0, n - 1}
        douglas_peucker(m, pts, 0, n - 1, tol, keep)
        return sorted(keep)
    f, d = farthest(m, range(1, n), lambda j: m.point(pts[0], pts[j]))
    keep = {0, f}
    douglas_peucker(m, pts, 0, f, tol, keep)
    douglas_peucker(m, pts, f, n, tol, keep)
    if len(keep) < 3:
        def third(j):
            return m.segment(pts[0], pts[f], pts[j]) if j < f else m.segment(pts[f], pts[0], pts[j])

        t, _ = farthest(m, [j for j in range(1, n) if j != f], third)
        keep.add(t)
    return sorted(keep)


# Shapes.


def destination(lat, lon, azi, dist):
    """The great circle's end, `dist` degrees from (lat, lon) at `azi`."""
    p, l, a, d = map(math.radians, (lat, lon, azi, dist))
    lat2 = math.asin(math.sin(p) * math.cos(d) + math.cos(p) * math.sin(d) * math.cos(a))
    lon2 = l + math.atan2(math.sin(a) * math.sin(d) * math.cos(p), math.cos(d) - math.sin(p) * math.sin(lat2))
    return math.degrees(lat2), math.degrees(math.remainder(lon2, 2 * math.pi))


def rounded(lat, lon, planar):
    if planar:
        return round(lat, 4), round(lon, 4)
    return round(lat, 6), start_lon(round(lon, 6)) or 0.0


def walk(rng, model):
    planar = model == "planar"
    lat = rng.uniform(-60, 60)
    lon = rng.uniform(-175, 175) if planar else rng.choice([rng.uniform(-180, 180), 179.0])
    heading = rng.uniform(0, 360)
    pts = [rounded(lat, lon, planar)]
    for _ in range(rng.randint(6, 24)):
        heading += rng.uniform(-50, 50)
        step = rng.uniform(0.1, 2.0)
        if planar:
            lat = max(-89.0, min(89.0, lat + step * math.cos(math.radians(heading))))
            lon = max(-179.0, min(179.0, lon + step * math.sin(math.radians(heading))))
        else:
            lat, lon = destination(lat, lon, heading, step)
            lat = max(-80.0, min(80.0, lat))
        pts.append(rounded(lat, lon, planar))
    return pts


def star(rng, model):
    planar = model == "planar"
    clat = rng.uniform(-60, 60)
    clon = rng.uniform(-170, 170) if planar else rng.choice([rng.uniform(-180, 180), 180.0])
    n = rng.randint(5, 20)
    cuts = sorted(rng.uniform(0, 360) for _ in range(n))
    pts = []
    for a in reversed(cuts):
        r = rng.uniform(1, 8)
        if planar:
            pts.append(rounded(clat + r * math.cos(math.radians(a)), clon + r * math.sin(math.radians(a)), True))
        else:
            pts.append(rounded(*destination(clat, clon, a, r), False))
    return pts


def distinct(pts):
    out = []
    for p in pts:
        if not out or out[-1] != p:
            out.append(p)
    if len(out) > 1 and out[-1] == out[0]:
        out.pop()
    return out


def cases(rng):
    out = []
    for model in ("planar", "geodesic", "rhumb"):
        m = Measure(model)
        made = 0
        tries = 0
        while made < 16 and tries < 400:
            tries += 1
            ring = made % 2 == 1
            pts = distinct(star(rng, model) if ring else walk(rng, model))
            if len(pts) < (4 if ring else 3):
                continue
            # Tolerances around the distances that matter, as the
            # shape's own scale says.
            if ring:
                scale = max(m.point(pts[0], p) for p in pts)
            else:
                scale = max(m.segment(pts[0], pts[-1], p) for p in pts)
            scale = math.sqrt(scale) if m.exact else scale
            scale = float(scale)
            if scale == 0:
                continue
            for f in (0.01, 0.05, 0.2, 0.6):
                tol = float(f"{scale * f * rng.uniform(0.8, 1.2):.6g}")
                try:
                    keep = simplify(model, pts, ring, tol)
                except Ambiguous:
                    continue
                out.append((model, ring, tol, pts, keep))
            made += 1
    return out


def num(x):
    """A Float64 that Temper reads back exactly."""
    text = repr(float(x))
    return text if "e" not in text else f"{float(x):.17e}"


def coords(points):
    return " ".join(f"{num(a)} {num(b)}" for a, b in points)


def main():
    rng = random.Random(1973)
    found = cases(rng)
    lines = []
    for model, ring, tol, pts, keep in found:
        lines.append(f'      "{model} {"ring" if ring else "line"} {num(tol)} {coords(pts)}')
        lines.append(f'      "keep {" ".join(str(k) for k in keep)}')
    text = f"""# Simplification cases

Generated by scripts/simplify.py; don't edit. {len(found)} lines and
rings simplified by Douglas and Peucker's algorithm, for planar edges
(tolerances in degrees), and geodesics and rhumb lines on a sphere
(tolerances in meters), by methods sharing no code with Geodessa's (see
the script). Each case is two lines: `MODEL line|ring TOLERANCE` and
the shape's latitude and longitude pairs, a ring's not repeating its
first; then `keep` and the indices of the positions kept.

The cases, one to a line:

    let simplifyCaseText = \"\"\"
{chr(10).join(lines)}
    ;
"""
    CASES.write_text(text)
    print(f"wrote {CASES.relative_to(ROOT)}: {len(found)} cases")


if __name__ == "__main__":
    main()
