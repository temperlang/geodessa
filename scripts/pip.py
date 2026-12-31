# /// script
# requires-python = ">=3.11"
# ///
"""Point in polygon cases, by methods independent of Geodessa's.

    uv run scripts/pip.py

Writes src/pip-cases.temper.md: polygons, each with points and where
each point is (0 outside, 1 inside, 2 on the boundary), for three edge
models:

- planar: rings with integer vertices, points on a half-integer grid
  (so on-edge points are exact), decided in exact rational arithmetic
  by the even-odd rule with a ray going east, where Geodessa's goes
  north, plus exact on-edge checks.
- geodesic, on a sphere: star-shaped polygons around a center, some
  around a pole or across the antimeridian, counterclockwise, decided
  by vector algebra: a point is inside when it's on the center's side
  of the great circle through the edge whose sector, seen from the
  center, holds it.
- rhumb, on a sphere: the same polygons with rhumb edges, decided in
  Mercator coordinates (longitude unrolled, isometric latitude), by
  the even-odd rule with a ray going east; a ring around a pole is
  closed through the pole, north for a ring going east and south for
  one going west, as Geodessa's right-hand rule says.

Points too near an edge to call in floating point are left out, but
vertices are kept, as boundary points.
"""

import math
import random
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "src/pip-cases.temper.md"


def ang_diff(x, y):
    """y - x in degrees, reduced to (-180, 180]."""
    d = math.remainder(y - x, 360.0)
    return 180.0 if d == -180.0 else d


# Planar, exact.


def planar_locate(ring, lat, lon):
    """0, 1, or 2 for a point in a ring of (lat, lon), as Fractions."""
    py, px = Fraction(lat), Fraction(lon)
    n = len(ring)
    inside = False
    for i in range(n):
        ay, ax = map(Fraction, ring[i])
        by, bx = map(Fraction, ring[(i + 1) % n])
        cross = (bx - ax) * (py - ay) - (by - ay) * (px - ax)
        if cross == 0 and min(ax, bx) <= px <= max(ax, bx) and min(ay, by) <= py <= max(ay, by):
            return 2
        # A ray east from the point, half-open in latitude.
        if (ay > py) != (by > py):
            x = ax + (py - ay) * (bx - ax) / (by - ay)
            if x > px:
                inside = not inside
    return 1 if inside else 0


def planar_polygons(rng):
    out = []
    for k in range(12):
        # Integer vertices around a center, some self-intersecting after
        # rounding, which the even-odd rule handles the same way.
        clat = rng.randint(-60, 60)
        clon = rng.choice([0, 100, 175, -178, rng.randint(-170, 170)])
        n = rng.randint(3, 9)
        angles = sorted(rng.uniform(0, 2 * math.pi) for _ in range(n))
        ring = []
        for a in angles:
            r = rng.uniform(2, 12)
            ring.append((clat + round(r * math.sin(a)), clon + round(r * math.cos(a))))
        if k % 3 == 0:
            ring.reverse()
        points = []
        for _ in range(30):
            lat = clat + rng.randint(-20, 20) / 2
            lon = clon + rng.randint(-20, 20) / 2
            points.append((lat, lon, planar_locate(ring, lat, lon)))
        for v in ring[:2]:
            points.append((v[0], v[1], planar_locate(ring, v[0], v[1])))
        out.append((f"planar {k}", "planar", ring, points))
    return out


# Sphere: vectors.


def vec(lat, lon):
    p, l = math.radians(lat), math.radians(lon)
    return (math.cos(p) * math.cos(l), math.cos(p) * math.sin(l), math.sin(p))


def det(a, b, c):
    return (
        a[0] * (b[1] * c[2] - b[2] * c[1])
        - a[1] * (b[0] * c[2] - b[2] * c[0])
        + a[2] * (b[0] * c[1] - b[1] * c[0])
    )


def destination(lat, lon, azi, dist):
    """The great circle's end, `dist` degrees from (lat, lon) at `azi`."""
    p, l, a, d = map(math.radians, (lat, lon, azi, dist))
    lat2 = math.asin(math.sin(p) * math.cos(d) + math.cos(p) * math.sin(d) * math.cos(a))
    lon2 = l + math.atan2(
        math.sin(a) * math.sin(d) * math.cos(p), math.cos(d) - math.sin(p) * math.sin(lat2)
    )
    return math.degrees(lat2), math.degrees(math.remainder(lon2, 2 * math.pi))


def rounded(lat, lon):
    return round(lat, 9), round(math.remainder(lon, 360.0), 9) or 0.0


def star(rng, clat, clon):
    """A counterclockwise star around a center, steps under 150°."""
    n = rng.randint(3, 9)
    while True:
        cuts = sorted(rng.uniform(0, 360) for _ in range(n))
        steps = [(cuts[(i + 1) % n] - cuts[i]) % 360 for i in range(n)]
        if max(steps) < 150:
            break
    # Azimuths turn clockwise, so going down them is counterclockwise.
    ring = []
    for a in reversed(cuts):
        ring.append(rounded(*destination(clat, clon, a, rng.uniform(3, 25))))
    return ring


def sphere_locate(center, ring, lat, lon):
    """In the star around `center`, by its sectors; None if too close."""
    c, p = vec(*center), vec(lat, lon)
    vs = [vec(*v) for v in ring]
    n = len(vs)
    for v in ring:
        if (lat, lon) == v or (abs(lat) == 90 and v[0] == lat):
            return 2
    for i in range(n):
        a, b = vs[i], vs[(i + 1) % n]
        turn = det(c, a, b)
        if det(c, a, p) * turn >= 0 and det(c, p, b) * turn >= 0:
            side, here = det(a, b, c), det(a, b, p)
            if abs(here) < 1e-8:
                return None
            return 1 if (side > 0) == (here > 0) else 0
    return None


def sphere_polygons(rng):
    out = []
    centers = [
        (30, 20), (-45, 179), (10, -179.5), (60, 90), (-20, -60), (0, 0),
        (88, 40), (89.5, -100), (-87, 10), (-89, 170), (75, 179), (-5, 120),
    ]
    for k, (clat, clon) in enumerate(centers):
        ring = star(rng, clat, clon)
        points = []
        tries = 0
        while len(points) < 30 and tries < 1000:
            tries += 1
            lat, lon = rounded(*destination(clat, clon, rng.uniform(0, 360), rng.uniform(0, 26)))
            want = sphere_locate((clat, clon), ring, lat, lon)
            if want is not None:
                points.append((lat, lon, want))
        for pole in (90.0, -90.0):
            if abs(clat - pole) < 32:
                want = sphere_locate((clat, clon), ring, pole, 0.0)
                if want is not None:
                    points.append((pole, 0.0, want))
        points.append((ring[0][0], ring[0][1], 2))
        out.append((f"geodesic {k}", "geodesic", ring, points))
    return out


# Sphere: Mercator.


def psi(lat):
    if abs(lat) == 90:
        return math.copysign(math.inf, lat)
    return math.asinh(math.tan(math.radians(lat)))


def plane_even_odd(poly, x, y):
    """Even-odd with a ray east; None if the point is too near an edge."""
    inside = False
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        if (ay > y) != (by > y):
            cx = ax + (y - ay) * (bx - ax) / (by - ay)
            if abs(cx - x) < 1e-9:
                return None
            if cx > x:
                inside = not inside
        elif abs(ay - y) < 1e-12:
            return None
    return inside


def rhumb_locate(ring, lat, lon):
    for v in ring:
        if (lat, lon) == v:
            return 2
    # Unrolled longitudes, as each edge goes the short way.
    xs = [ring[0][1]]
    for i in range(1, len(ring) + 1):
        xs.append(xs[-1] + ang_diff(ring[i - 1][1], ring[i % len(ring)][1]))
    turns = round((xs[-1] - xs[0]) / 360)
    poly = [(xs[i], psi(ring[i][0])) for i in range(len(ring))]
    if turns != 0:
        # Close the ring through the pole it goes around.
        big = math.copysign(1e3, turns)
        poly = poly + [(xs[-1], psi(ring[0][0])), (xs[-1], big), (xs[0], big)]
    y = psi(lat)
    if not math.isfinite(y):
        if turns == 0:
            return 0
        return 1 if (y > 0) == (turns > 0) else 0
    lo, hi = min(x for x, _ in poly), max(x for x, _ in poly)
    hits = []
    for k in range(-2, 3):
        x = lon + 360 * k
        if lo - 1 <= x <= hi + 1:
            if any(abs(x - px) < 1e-9 for px, _ in poly):
                return None
            r = plane_even_odd(poly, x, y)
            if r is None:
                return None
            hits.append(r)
    return 1 if any(hits) else 0


def rhumb_polygons(rng):
    out = []
    centers = [
        (30, 20), (-45, 179), (10, -179.5), (60, 90), (-20, -60), (0, 0),
        (88, 40), (89.5, -100), (-87, 10), (-89, 170), (75, 179), (-5, 120),
    ]
    for k, (clat, clon) in enumerate(centers):
        ring = star(rng, clat, clon)
        points = []
        tries = 0
        while len(points) < 30 and tries < 1000:
            tries += 1
            lat, lon = rounded(*destination(clat, clon, rng.uniform(0, 360), rng.uniform(0, 26)))
            want = rhumb_locate(ring, lat, lon)
            if want is not None:
                points.append((lat, lon, want))
        for pole in (90.0, -90.0):
            if abs(clat - pole) < 32:
                points.append((pole, 0.0, rhumb_locate(ring, pole, 0.0)))
        points.append((ring[0][0], ring[0][1], 2))
        out.append((f"rhumb {k}", "rhumb", ring, points))
    return out


def num(x):
    """A Float64 that Temper reads back exactly."""
    text = repr(float(x))
    return text if "e" not in text else f"{float(x):.17e}"


def main():
    rng = random.Random(7946)
    polygons = planar_polygons(rng) + sphere_polygons(rng) + rhumb_polygons(rng)
    lines = []
    for name, model, ring, points in polygons:
        coords = " ".join(f"{num(a)} {num(b)}" for a, b in ring)
        lines.append(f'      "{model} {name.split()[1]} {coords}')
        for lat, lon, want in points:
            lines.append(f'      "{want} {num(lat)} {num(lon)}')
    count = sum(len(p[3]) for p in polygons)
    text = f"""# Point in polygon cases

Generated by scripts/pip.py; don't edit. {len(polygons)} polygons and
{count} points: planar ones decided in exact rational arithmetic, and
geodesic and rhumb ones on a sphere by vector algebra and Mercator
coordinates. A line with a model, a number, and the ring's latitude and
longitude pairs starts a polygon; each line after it is a point, as
where it is (0 outside, 1 inside, 2 on the boundary), latitude, and
longitude.

    let pipCaseText = \"\"\"
{chr(10).join(lines)}
    ;
"""
    CASES.write_text(text)
    print(f"wrote {CASES.relative_to(ROOT)}: {len(polygons)} polygons, {count} points")


if __name__ == "__main__":
    main()
