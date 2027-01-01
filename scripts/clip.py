# /// script
# requires-python = ">=3.11"
# ///
"""Clipping cases, by methods independent of Geodessa's.

    uv run scripts/clip.py

Writes src/clip-cases.temper.md: lines and polygons clipped to boxes,
some across the antimeridian, with planar edges, in exact rational
arithmetic:

- line: a line and a box, and the pieces of the line in the box (its
  boundary included), each segment's part found by intersecting the
  four sides' ranges of its parameter. Pieces meet where a segment's
  part ends at its end and the next one's starts at its start; a piece
  that's only a point is dropped.
- polygon: a polygon (a star around a center, with a smaller star for
  a hole in some) and a box, with the area of what's in the box, found
  by Sutherland and Hodgman's algorithm ring by ring (whose bridges
  along the box have no area), and points, each where it is in the
  clipped polygon (0 outside, 1 inside), by the even-odd rule in the
  polygon and the box's interior. Points on or very near a boundary are
  left out.

A box across the antimeridian is two, from its west side to 180 and
from -180 to its east side. Some shapes have integer coordinates, so
vertices on the box's sides and edges along them, where clipping
usually goes wrong, are common.
"""

import math
import random
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "src/clip-cases.temper.md"


def boxes_of(box):
    """A box (s, w, n, e) as one or two that don't cross the antimeridian."""
    s, w, n, e = box
    if w <= e:
        return [box]
    return [(s, w, n, 180.0), (s, -180.0, n, e)]


# Lines.


def segment_range(a, b, box):
    """The exact range of t in [0, 1] for which a + t (b - a) is in the
    closed box, or None. Points are (lat, lon)."""
    s, w, n, e = map(F, box)
    ay, ax = map(F, a)
    by, bx = map(F, b)
    lo, hi = F(0), F(1)
    for start, step, low, high in ((ax, bx - ax, w, e), (ay, by - ay, s, n)):
        if step == 0:
            if not low <= start <= high:
                return None
            continue
        t1, t2 = (low - start) / step, (high - start) / step
        if t1 > t2:
            t1, t2 = t2, t1
        lo, hi = max(lo, t1), min(hi, t2)
    if lo > hi:
        return None
    return lo, hi


def at(a, b, t):
    return (F(a[0]) + (F(b[0]) - F(a[0])) * t, F(a[1]) + (F(b[1]) - F(a[1])) * t)


def clip_line(pts, box):
    pieces = []
    for one in boxes_of(box):
        piece = None
        for i in range(len(pts) - 1):
            r = segment_range(pts[i], pts[i + 1], one)
            if r is None:
                if piece:
                    pieces.append(piece)
                piece = None
                continue
            lo, hi = r
            p, q = at(pts[i], pts[i + 1], lo), at(pts[i], pts[i + 1], hi)
            if piece is not None and lo == 0:
                if piece[-1] != q:
                    piece.append(q)
            else:
                if piece:
                    pieces.append(piece)
                piece = [p] if p == q else [p, q]
            if hi != 1:
                pieces.append(piece)
                piece = None
        if piece:
            pieces.append(piece)
    return [p for p in pieces if len(p) >= 2]


# Polygons.


def area2(ring):
    """Twice the signed area of a ring of (lat, lon) Fractions."""
    total = F(0)
    for i in range(len(ring)):
        (ay, ax), (by, bx) = ring[i], ring[(i + 1) % len(ring)]
        total += ax * by - bx * ay
    return total


def sutherland_hodgman(ring, box):
    s, w, n, e = map(F, box)
    pts = [tuple(map(F, p)) for p in ring]
    # Each side as (coordinate index, bound, keep >= bound).
    for k, bound, above in ((1, w, True), (1, e, False), (0, s, True), (0, n, False)):
        if not pts:
            break

        def inside(p):
            return p[k] >= bound if above else p[k] <= bound

        out = []
        for i in range(len(pts)):
            p, q = pts[i], pts[(i + 1) % len(pts)]
            if inside(p):
                out.append(p)
            if inside(p) != inside(q):
                t = (bound - p[k]) / (q[k] - p[k])
                out.append((p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t))
        pts = out
    return pts


def clipped_area(rings, box):
    total = F(0)
    for one in boxes_of(box):
        for i, ring in enumerate(rings):
            a = abs(area2(sutherland_hodgman(ring, one))) / 2
            total += a if i == 0 else -a
    return total


def on_segment(p, a, b):
    py, px = p
    (ay, ax), (by, bx) = a, b
    cross = (bx - ax) * (py - ay) - (by - ay) * (px - ax)
    return cross == 0 and min(ax, bx) <= px <= max(ax, bx) and min(ay, by) <= py <= max(ay, by)


def near_segment(p, a, b, eps):
    py, px = map(float, p)
    (ay, ax), (by, bx) = (tuple(map(float, a)), tuple(map(float, b)))
    dx, dy = bx - ax, by - ay
    len2 = dx * dx + dy * dy
    t = 0.0 if len2 == 0 else max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / len2))
    return math.hypot(px - ax - t * dx, py - ay - t * dy) < eps


def locate(rings, box, p):
    """1 inside, 0 outside, or None on or near a boundary."""
    py, px = map(F, p)
    edges = []
    for ring in rings:
        r = [tuple(map(F, q)) for q in ring]
        edges += [(r[i], r[(i + 1) % len(r)]) for i in range(len(r))]
    for one in boxes_of(box):
        s, w, n, e = map(F, one)
        corners = [(s, w), (s, e), (n, e), (n, w)]
        edges += [(corners[i], corners[(i + 1) % 4]) for i in range(4)]
    for a, b in edges:
        if on_segment((py, px), a, b) or near_segment((py, px), a, b, 1e-7):
            return None
    in_box = any(F(o[0]) < py < F(o[2]) and F(o[1]) < px < F(o[3]) for o in boxes_of(box))
    inside = False
    for ring in rings:
        r = [tuple(map(F, q)) for q in ring]
        for i in range(len(r)):
            (ay, ax), (by, bx) = r[i], r[(i + 1) % len(r)]
            if (ay > py) != (by > py):
                x = ax + (py - ay) * (bx - ax) / (by - ay)
                if x > px:
                    inside = not inside
    return 1 if inside and in_box else 0


def segments_cross(a, b, c, d):
    def orient(p, q, r):
        v = (q[1] - p[1]) * (r[0] - p[0]) - (q[0] - p[0]) * (r[1] - p[1])
        return (v > 0) - (v < 0)

    o1, o2, o3, o4 = orient(a, b, c), orient(a, b, d), orient(c, d, a), orient(c, d, b)
    if o1 != o2 and o3 != o4:
        return True
    return (o1 == 0 and on_segment(c, a, b)) or (o2 == 0 and on_segment(d, a, b)) or (
        o3 == 0 and on_segment(a, c, d)) or (o4 == 0 and on_segment(b, c, d))


def simple(rings):
    """Whether the rings' edges meet only where neighbors share a vertex."""
    edges = []
    for k, ring in enumerate(rings):
        r = [tuple(map(F, q)) for q in ring]
        if len(set(r)) != len(r):
            return False
        edges += [(k, i, len(r), r[i], r[(i + 1) % len(r)]) for i in range(len(r))]
    for x in range(len(edges)):
        for y in range(x + 1, len(edges)):
            k1, i1, n1, a, b = edges[x]
            k2, i2, n2, c, d = edges[y]
            if k1 == k2 and (i2 == i1 + 1 or (i1 == 0 and i2 == n1 - 1)):
                continue
            if segments_cross(a, b, c, d):
                return False
    return True


# Shapes.


def star(rng, clat, clon, lo, hi, grid, clockwise=False):
    n = rng.randint(4, 12)
    cuts = sorted(rng.uniform(0, 360) for _ in range(n))
    if not clockwise:
        cuts.reverse()
    pts = []
    for a in cuts:
        r = rng.uniform(lo, hi)
        lat, lon = clat + r * math.cos(math.radians(a)), clon + r * math.sin(math.radians(a))
        pts.append((float(round(lat)), float(round(lon))) if grid else (round(lat, 4), round(lon, 4)))
    out = []
    for p in pts:
        if not out or out[-1] != p:
            out.append(p)
    if len(out) > 1 and out[-1] == out[0]:
        out.pop()
    return out


def walk(rng, clat, clon, grid):
    pts = [(clat, clon)]
    heading = rng.uniform(0, 360)
    for _ in range(rng.randint(3, 20)):
        heading += rng.uniform(-100, 100)
        step = rng.uniform(0.5, 3)
        lat, lon = pts[-1]
        lat = max(-89.0, min(89.0, lat + step * math.cos(math.radians(heading))))
        lon = max(-180.0, min(180.0, lon + step * math.sin(math.radians(heading))))
        pts.append((float(round(lat)), float(round(lon))) if grid else (round(lat, 4), round(lon, 4)))
    out = []
    for p in pts:
        if not out or out[-1] != p:
            out.append(p)
    return out


def box_near(rng, clat, clon, size, grid, across):
    if across:
        w, e = rng.choice([174.0, 176.5, 178.0]), rng.choice([-178.0, -176.0, -173.5])
    else:
        w = clon + rng.uniform(-size, size / 2)
        e = w + rng.uniform(size / 3, size * 1.5)
    s = clat + rng.uniform(-size, size / 2)
    n = s + rng.uniform(size / 3, size * 1.5)
    if grid:
        s, w, n, e = (float(round(x)) for x in (s, w, n, e))
        if n <= s:
            n = s + 1
        if not across and e <= w:
            e = w + 1
    else:
        s, w, n, e = (round(x, 3) for x in (s, w, n, e))
    return s, max(-180.0, w), min(90.0, n), min(180.0, e)


def line_cases(rng):
    out = []
    while len(out) < 60:
        grid = len(out) % 2 == 0
        across = len(out) % 5 == 4
        clat = float(round(rng.uniform(-60, 60)))
        clon = rng.choice([177.0, -177.0]) if across else float(round(rng.uniform(-170, 170)))
        pts = walk(rng, clat, clon, grid)
        if len(pts) < 2:
            continue
        box = box_near(rng, clat, clon, 4, grid, across)
        out.append((box, pts, clip_line(pts, box)))
    return out


def polygon_cases(rng):
    out = []
    tries = 0
    while len(out) < 60 and tries < 5000:
        tries += 1
        grid = len(out) % 2 == 0
        across = len(out) % 5 == 4
        clat = float(round(rng.uniform(-60, 60)))
        clon = rng.choice([174.0, -174.0]) if across else float(round(rng.uniform(-170, 170)))
        size = 10 if grid else 6
        rings = [star(rng, clat, clon, size / 3, size * 0.6 if across else size, grid)]
        if len(out) % 3 == 1:
            rings.append(star(rng, clat, clon, size / 12, size / 4, grid, clockwise=True))
        if any(len(r) < 3 for r in rings) or not simple(rings):
            continue
        if any(abs(p[1]) > 180 for r in rings for p in r):
            continue
        box = box_near(rng, clat, clon, size, grid, across)
        area = clipped_area(rings, box)
        points = []
        s, w, n, e = box
        while len(points) < 20:
            if rng.random() < 0.7:
                lat = rng.uniform(s, n)
                lon = rng.uniform(w, e) if w <= e else rng.choice([rng.uniform(w, 180), rng.uniform(-180, e)])
            else:
                lat, lon = clat + rng.uniform(-size, size), clon + rng.uniform(-size, size)
            lat, lon = round(lat, 6), round(lon, 6)
            if abs(lon) > 180 or abs(lat) > 90:
                continue
            want = locate(rings, box, (lat, lon))
            if want is not None:
                points.append((lat, lon, want))
        out.append((box, rings, area, points))
    return out


def num(x):
    """A Float64 that Temper reads back exactly."""
    text = repr(float(x))
    return text if "e" not in text else f"{float(x):.17e}"


def coords(points):
    return " ".join(f"{num(a)} {num(b)}" for a, b in points)


def main():
    rng = random.Random(2026)
    lines = []
    line_found = line_cases(rng)
    polygon_found = polygon_cases(rng)
    pieces = 0
    for box, pts, cut in line_found:
        lines.append(f'      "line {coords([box[:2], box[2:]])} {coords(pts)}')
        for piece in cut:
            lines.append(f'      "piece {coords(piece)}')
            pieces += 1
    count = 0
    for box, rings, area, points in polygon_found:
        lines.append(f'      "polygon {coords([box[:2], box[2:]])} {num(area)}')
        for ring in rings:
            lines.append(f'      "ring {coords(ring)}')
        for lat, lon, want in points:
            lines.append(f'      "{want} {num(lat)} {num(lon)}')
            count += 1
    text = f"""# Clipping cases

Generated by scripts/clip.py; don't edit. {len(line_found)} lines, in
{pieces} pieces, and {len(polygon_found)} polygons, with {count} points,
clipped to boxes, some across the antimeridian, with planar edges, in
exact arithmetic by methods sharing no code with Geodessa's (see the
script). Each line is one of:

- `line SOUTH WEST NORTH EAST` and the line's latitude and longitude
  pairs, followed by its pieces in the box, each `piece` and its pairs;
- `polygon SOUTH WEST NORTH EAST AREA`, the area in the box in square
  degrees, followed by its rings, each `ring` and its pairs, the first
  not repeated, then points, each where it is (0 outside, 1 inside),
  its latitude, and its longitude.

The cases, one to a line:

    let clipCaseText = \"\"\"
{chr(10).join(lines)}
    ;
"""
    CASES.write_text(text)
    print(f"wrote {CASES.relative_to(ROOT)}: {len(line_found)} lines, {pieces} pieces, {len(polygon_found)} polygons, {count} points")


if __name__ == "__main__":
    main()
