# /// script
# requires-python = ">=3.11"
# ///
"""Bounding box and antimeridian cases, by methods independent of
Geodessa's.

    uv run scripts/antimeridian.py

Writes src/antimeridian-cases.temper.md, three kinds of cases, for
three edge models (planar, and geodesic and rhumb on a sphere):

- box: a line or a ring, and its bounding box, with the antimeridian
  allowed inside the box or not. Planar boxes are the positions'
  extremes; geodesic ones add each great circle arc's highest and
  lowest points, by vector algebra; rhumb ones need only the ends,
  since a rhumb line's latitude is monotonic. A ring around a pole
  holds it, by the right-hand rule. Longitudes are the smallest arc of
  the circle holding every edge, found by trying every edge's start as
  the box's west side.
- crossing: an edge across the antimeridian, and the latitude where it
  crosses: planar ones in exact rational arithmetic, great circles by
  the intersection of their plane with the antimeridian's, and rhumb
  lines straight in longitude and isometric latitude.
- cut: a ring across the antimeridian, some around a pole, and points,
  with where each is (0 outside, 1 inside), which the ring's pieces,
  once cut, must agree with. Planar ones are decided in the plane with
  longitudes unrolled, geodesic ones by the sectors of a star-shaped
  ring seen from its center, and rhumb ones in Mercator coordinates.

Points too near an edge to call in floating point are left out, and so
are shapes whose boxes could go two ways.
"""

import math
import random
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "src/antimeridian-cases.temper.md"


def ang_diff(x, y):
    """y - x in degrees, reduced to (-180, 180]."""
    d = math.remainder(y - x, 360.0)
    return 180.0 if d == -180.0 else d


def start_lon(x):
    """A longitude in [-180, 180)."""
    r = math.remainder(x, 360.0)
    return -180.0 if r == 180.0 else r


def end_lon(x):
    """A longitude in (-180, 180]."""
    r = math.remainder(x, 360.0)
    return 180.0 if r == -180.0 else r


# Sphere geometry.


def vec(lat, lon):
    p, l = math.radians(lat), math.radians(lon)
    return (math.cos(p) * math.cos(l), math.cos(p) * math.sin(l), math.sin(p))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def unit(a):
    r = math.sqrt(dot(a, a))
    return (a[0] / r, a[1] / r, a[2] / r)


def det(a, b, c):
    return dot(a, cross(b, c))


def latitude(v):
    return math.degrees(math.atan2(v[2], math.hypot(v[0], v[1])))


def destination(lat, lon, azi, dist):
    """The great circle's end, `dist` degrees from (lat, lon) at `azi`."""
    p, l, a, d = map(math.radians, (lat, lon, azi, dist))
    lat2 = math.asin(math.sin(p) * math.cos(d) + math.cos(p) * math.sin(d) * math.cos(a))
    lon2 = l + math.atan2(math.sin(a) * math.sin(d) * math.cos(p), math.cos(d) - math.sin(p) * math.sin(lat2))
    return math.degrees(lat2), math.degrees(math.remainder(lon2, 2 * math.pi))


def rounded(lat, lon):
    return round(lat, 6), start_lon(round(lon, 6)) or 0.0


def psi(lat):
    if abs(lat) == 90:
        return math.copysign(math.inf, lat)
    return math.asinh(math.tan(math.radians(lat)))


def great_circle_extremes(a, b):
    """The highest and lowest latitudes on the shorter great circle arc
    from a to b, as (lat, lon) pairs."""
    va, vb = vec(*a), vec(*b)
    n = cross(va, vb)
    lats = [a[0], b[0]]
    if dot(n, n) < 1e-30:
        return min(lats), max(lats)
    n = unit(n)
    for z in (1.0, -1.0):
        # The circle's point nearest the pole, and whether the arc has it.
        h = (-z * n[2] * n[0], -z * n[2] * n[1], z - z * n[2] * n[2])
        if dot(h, h) < 1e-30:
            continue
        h = unit(h)
        if det(n, va, h) > 0 and det(n, h, vb) > 0:
            lats.append(latitude(h))
    return min(lats), max(lats)


# Boxes.


def edges_of(points, ring):
    n = len(points)
    return [(points[i], points[(i + 1) % n]) for i in range(n if ring else n - 1)]


def turns(points):
    total = math.fsum(ang_diff(a[1], b[1]) for a, b in edges_of(points, True))
    return round(total / 360)


def box(model, points, ring, across):
    """(south, west, north, east), or None if it could go two ways."""
    lats = [p[0] for p in points]
    south, north = min(lats), max(lats)
    # Arcs of longitude, as (start, length, end), with exact ends.
    arcs = [(start_lon(p[1]), 0.0, start_lon(p[1])) for p in points]
    for a, b in edges_of(points, ring):
        if model == "planar":
            lo, hi = min(a[1], b[1]), max(a[1], b[1])
            arcs.append((start_lon(lo), hi - lo, end_lon(hi)))
            continue
        d = ang_diff(a[1], b[1])
        assert abs(d) != 180
        arcs.append((start_lon(a[1]), d, end_lon(b[1])) if d >= 0 else (start_lon(b[1]), -d, end_lon(a[1])))
        if model == "geodesic":
            lo, hi = great_circle_extremes(a, b)
            south, north = min(south, lo), max(north, hi)
    full = False
    if model != "planar" and ring:
        t = turns(points)
        if t == 1:
            north, full = 90.0, True
        elif t == -1:
            south, full = -90.0, True
    if full or any(length >= 360 for _, length, _ in arcs):
        return south, -180.0, north, 180.0
    if model == "planar" and not across:
        lons = [p[1] for p in points]
        return south, min(lons), north, max(lons)
    if not across:
        if any(s + length > 180 for s, length, _ in arcs):
            return south, -180.0, north, 180.0
        return south, min(s for s, _, _ in arcs), north, max(e for _, _, e in arcs)
    # Every arc's start, tried as the west side: the smallest span wins.
    spans = []
    for w, _, _ in arcs:
        far = max(arcs, key=lambda arc: (arc[0] - w) % 360 + arc[1])
        spans.append(((far[0] - w) % 360 + far[1], w, far[2]))
    spans.sort()
    if spans[0][0] >= 360 - 1e-9:
        return south, -180.0, north, 180.0
    distinct = [s for s in spans if s[1] != spans[0][1]]
    if distinct and distinct[0][0] - spans[0][0] < 1e-6:
        return None
    _, west, east = spans[0]
    return south, west, north, east


def star(rng, clat, clon, lo=3, hi=20):
    """A counterclockwise star around a center, steps under 150°."""
    n = rng.randint(3, 9)
    while True:
        cuts = sorted(rng.uniform(0, 360) for _ in range(n))
        steps = [(cuts[(i + 1) % n] - cuts[i]) % 360 for i in range(n)]
        if max(steps) < 150:
            break
    return [rounded(*destination(clat, clon, a, rng.uniform(lo, hi))) for a in reversed(cuts)]


def path(rng, clat, clon):
    """A line of a few great circle steps."""
    points = [rounded(clat, clon)]
    for _ in range(rng.randint(1, 5)):
        points.append(rounded(*destination(*points[-1], rng.uniform(0, 360), rng.uniform(2, 40))))
    return points


def planar_shape(rng, clat, clon):
    """Integer-ish positions around a center, longitudes wrapped."""
    n = rng.randint(2, 7)
    out = []
    for _ in range(n):
        lat = max(-90, min(90, clat + rng.randint(-20, 20) / 2))
        out.append((lat, start_lon(clon + rng.randint(-30, 30) / 2)))
    return out


def no_half_turns(points, ring):
    return all(abs(ang_diff(a[1], b[1])) not in (0.0, 180.0) for a, b in edges_of(points, ring))


def box_cases(rng):
    out = []
    centers = [(30, 20), (-45, 179), (10, -179.5), (60, 90), (-20, -60), (0, 0), (88, 40), (-87, 10), (75, 179)]
    for clat, clon in centers:
        for ring in (True, False):
            while True:
                points = planar_shape(rng, clat, clon)
                if ring and len(points) < 3:
                    continue
                cases = [("planar", across, box("planar", points, ring, across)) for across in (False, True)]
                if all(c[2] is not None for c in cases):
                    out += [(m, ring, across, points, b) for m, across, b in cases]
                    break
    for model in ("geodesic", "rhumb"):
        for clat, clon in centers:
            for ring in (True, False):
                while True:
                    points = star(rng, clat, clon) if ring else path(rng, clat, clon)
                    if not no_half_turns(points, ring):
                        continue
                    cases = [(model, across, box(model, points, ring, across)) for across in (False, True)]
                    if all(c[2] is not None for c in cases):
                        out += [(m, ring, across, points, b) for m, across, b in cases]
                        break
    return out


# Crossings.


def crossing_lat(model, a, b):
    """Where an edge from a to b, the short way, crosses the antimeridian."""
    d = ang_diff(a[1], b[1])
    x = (180.0 if d > 0 else -180.0) - a[1]
    if model == "planar":
        t = Fraction(x) / Fraction(d)
        return float(Fraction(a[0]) + (Fraction(b[0]) - Fraction(a[0])) * t)
    if model == "rhumb":
        pa, pb = psi(a[0]), psi(b[0])
        return math.degrees(math.atan(math.sinh(pa + (pb - pa) * (x / d))))
    # The great circle's plane meets the antimeridian's half of the plane
    # y = 0 where x < 0.
    n = cross(vec(*a), vec(*b))
    p = cross((0.0, 1.0, 0.0), n)
    if p[0] > 0:
        p = (-p[0], -p[1], -p[2])
    return latitude(p)


def crossing_cases(rng):
    out = []
    for model in ("planar", "geodesic", "rhumb"):
        for k in range(12):
            a = (round(rng.uniform(-80, 80), 6), round(rng.uniform(120, 179.9), 6))
            b = (round(rng.uniform(-80, 80), 6), round(rng.uniform(-179.9, -120), 6))
            if k % 2:
                a, b = b, a
            out.append((model, a, b, crossing_lat(model, a, b)))
    return out


# Cut rings: where points are, by the whole ring.


def plane_even_odd(poly, x, y):
    """Even-odd with a ray east; None if the point is too near an edge."""
    inside = False
    n = len(poly)
    for i in range(n):
        ax, ay = poly[i]
        bx, by = poly[(i + 1) % n]
        if (ay > y) != (by > y):
            cx = ax + (y - ay) * (bx - ax) / (by - ay)
            if abs(cx - x) < 1e-7:
                return None
            if cx > x:
                inside = not inside
        elif abs(ay - y) < 1e-9:
            return None
    return inside


def unrolled_locate(ring, lat, lon, f):
    """Even-odd in the plane of unrolled longitude and f(latitude), a
    ring around a pole closed through it (north for one going east)."""
    xs = [ring[0][1]]
    for i in range(1, len(ring) + 1):
        xs.append(xs[-1] + ang_diff(ring[i - 1][1], ring[i % len(ring)][1]))
    t = round((xs[-1] - xs[0]) / 360)
    poly = [(xs[i], f(ring[i][0])) for i in range(len(ring))]
    if t != 0:
        big = math.copysign(1e3, t)
        poly = poly + [(xs[-1], f(ring[0][0])), (xs[-1], big), (xs[0], big)]
    y = f(lat)
    lo, hi = min(x for x, _ in poly), max(x for x, _ in poly)
    hits = []
    for k in range(-2, 3):
        x = lon + 360 * k
        if lo - 1 <= x <= hi + 1:
            r = plane_even_odd(poly, x, y)
            if r is None:
                return None
            hits.append(r)
    return 1 if any(hits) else 0


def sphere_locate(center, ring, lat, lon):
    """In the star around `center`, by its sectors; None if too close."""
    c, p = vec(*center), vec(lat, lon)
    vs = [vec(*v) for v in ring]
    n = len(vs)
    for i in range(n):
        a, b = vs[i], vs[(i + 1) % n]
        turn = det(c, a, b)
        if det(c, a, p) * turn >= 0 and det(c, p, b) * turn >= 0:
            side, here = det(a, b, c), det(a, b, p)
            if abs(here) < 1e-8:
                return None
            return 1 if (side > 0) == (here > 0) else 0
    return None


def planar_star(rng, clat, clon):
    """A counterclockwise star in the longitude and latitude plane."""
    n = rng.randint(3, 9)
    while True:
        cuts = sorted(rng.uniform(0, 2 * math.pi) for _ in range(n))
        steps = [(cuts[(i + 1) % n] - cuts[i]) % (2 * math.pi) for i in range(n)]
        if max(steps) < 2.5:
            break
    out = []
    for a in cuts:
        r = rng.uniform(2, 15)
        out.append((round(clat + r * math.sin(a), 6), start_lon(round(clon + r * math.cos(a), 6))))
    return out


def polar_ring(rng, north):
    """A ring around a pole, east around the north one, west around the
    south, steps under 150°."""
    n = rng.randint(4, 9)
    while True:
        cuts = sorted(rng.uniform(-180, 180) for _ in range(n))
        steps = [(cuts[(i + 1) % n] - cuts[i]) % 360 for i in range(n)]
        if max(steps) < 150:
            break
    if not north:
        cuts.reverse()
    sign = 1 if north else -1
    return [(round(sign * rng.uniform(55, 85), 6), round(c, 6)) for c in cuts]


def cut_cases(rng):
    out = []
    for model in ("planar", "geodesic", "rhumb"):
        shapes = []
        for clat in (-40, 0, 30, 70):
            clon = rng.choice([179.0, -179.5, 180.0, 175.0])
            center = (clat, clon)
            ring = planar_star(rng, clat, clon) if model == "planar" else star(rng, clat, clon, 3, 18)
            shapes.append((center, ring))
        for north in (True, False):
            shapes.append((None, polar_ring(rng, north)))
        for center, ring in shapes:
            if not no_half_turns(ring, True):
                continue
            points = []
            tries = 0
            while len(points) < 25 and tries < 2000:
                tries += 1
                if center is None:
                    lat = round(math.copysign(rng.uniform(45, 89.5), ring[0][0]), 6)
                    lon = round(rng.uniform(-180, 180), 6)
                elif model == "planar":
                    lat = round(center[0] + rng.uniform(-17, 17), 6)
                    lon = start_lon(round(center[1] + rng.uniform(-17, 17), 6))
                else:
                    lat, lon = rounded(*destination(*center, rng.uniform(0, 360), rng.uniform(0, 19)))
                if abs(abs(lon) - 180) < 1e-5 or abs(lat) > 89.99:
                    continue
                if model == "planar":
                    want = unrolled_locate(ring, lat, lon, lambda y: y)
                elif model == "rhumb":
                    want = unrolled_locate(ring, lat, lon, psi)
                elif center is None:
                    # A ring around a pole is star-shaped about it.
                    want = sphere_locate((math.copysign(90.0, ring[0][0]), 0.0), ring, lat, lon)
                else:
                    want = sphere_locate(center, ring, lat, lon)
                if want is not None:
                    points.append((lat, lon, want))
            out.append((model, ring, points))
    return out


def num(x):
    """A Float64 that Temper reads back exactly."""
    text = repr(float(x))
    return text if "e" not in text else f"{float(x):.17e}"


def coords(points):
    return " ".join(f"{num(a)} {num(b)}" for a, b in points)


def main():
    rng = random.Random(7946)
    boxes = box_cases(rng)
    crossings = crossing_cases(rng)
    cuts = cut_cases(rng)
    lines = []
    for model, ring, across, points, b in boxes:
        shape = "ring" if ring else "line"
        flag = "across" if across else "within"
        lines.append(f'      "box {model} {shape} {flag} {coords([b[:2], b[2:]])} {coords(points)}')
    for model, a, b, lat in crossings:
        lines.append(f'      "crossing {model} {coords([a, b])} {num(lat)}')
    count = 0
    for model, ring, points in cuts:
        lines.append(f'      "cut {model} {coords(ring)}')
        for lat, lon, want in points:
            lines.append(f'      "{want} {num(lat)} {num(lon)}')
            count += 1
    text = f"""# Bounding box and antimeridian cases

Generated by scripts/antimeridian.py; don't edit. {len(boxes)} bounding
boxes, {len(crossings)} antimeridian crossings, and {len(cuts)} rings
cut at the antimeridian with {count} points, for planar edges, and
geodesics and rhumb lines on a sphere, by methods sharing no code with
Geodessa's (see the script). Each line is one of:

- `box MODEL ring|line across|within SOUTH WEST NORTH EAST` and the
  shape's latitude and longitude pairs;
- `crossing MODEL LAT1 LON1 LAT2 LON2 LAT`, an edge and the latitude
  where it crosses the antimeridian;
- `cut MODEL` and a ring's latitude and longitude pairs, followed by
  points, each where it is (0 outside, 1 inside), its latitude, and
  its longitude.

The cases, one to a line:

    let antimeridianCaseText = \"\"\"
{chr(10).join(lines)}
    ;
"""
    CASES.write_text(text)
    print(f"wrote {CASES.relative_to(ROOT)}: {len(boxes)} boxes, {len(crossings)} crossings, {len(cuts)} cut rings, {count} points")


if __name__ == "__main__":
    main()
