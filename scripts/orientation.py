# /// script
# requires-python = ">=3.11"
# ///
"""Orientation cases within rounding of lines, in exact rational arithmetic.

    uv run scripts/orientation.py

Writes src/orientation-cases.temper.md, where the plain floating-point
formulas go wrong, each case decided with Fractions:

- grid: points a few ulps apart near a line through two far points
  (Kettner and others' classroom examples, and one at Sydney's
  coordinates), each row the signs of orient2d along x.
- orient: random triples near lines, each rounded from a line and
  nudged by a few ulps, or exactly on a line y = m x whose differences
  round, with the sign of the determinant.
- near: polygons with float vertices and points rounded from their
  edges, nudged by an ulp or two, each where it is (0 outside, 1
  inside, 2 on the boundary), by the even-odd rule with a ray going
  east (pip.py's planar_locate).
- wind: thin rings, near or on a line, with the sign of their area.
- onedge: a segment and a point between its ends, 1 when the point is
  exactly on it.
- clip: a box, a segment grazing a corner or ending within ulps of a
  side, and what's in the box: -1 nothing, else 2 when the part starts
  at the segment's start plus 1 when it ends at its end (clip.py's
  segment_range).
- holes: a polygon whose hole has a vertex within ulps of the exterior
  ring, 1 when the hole isn't inside it.

It also prints how many cases the plain formulas get wrong.
"""

import math
import random
import sys
from fractions import Fraction as F
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent))
from clip import segment_range  # noqa: E402
from pip import planar_locate  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "src/orientation-cases.temper.md"
U = 2.0**-53


def sign(x):
    return (x > 0) - (x < 0)


def exact_orient(ax, ay, bx, by, cx, cy):
    ax, ay, bx, by, cx, cy = map(F, (ax, ay, bx, by, cx, cy))
    return sign((ax - cx) * (by - cy) - (ay - cy) * (bx - cx))


def plain_orient(ax, ay, bx, by, cx, cy):
    return sign((ax - cx) * (by - cy) - (ay - cy) * (bx - cx))


def nudge(x, k):
    for _ in range(abs(k)):
        x = math.nextafter(x, math.inf if k > 0 else -math.inf)
    return x


def num(x):
    """A Float64 that Temper reads back exactly."""
    text = repr(float(x))
    if "e" in text:
        mantissa, exponent = text.split("e")
        text = f"{mantissa}e{int(exponent)}"
    return text


class Plain:
    """Counts of cases and of the plain formulas' mistakes."""

    def __init__(self):
        self.counts = {}

    def add(self, kind, wrong):
        total, bad = self.counts.get(kind, (0, 0))
        self.counts[kind] = (total + 1, bad + bool(wrong))


def picked(candidate, kind, plain, wrong, right):
    """Cases from candidate(), which gives a line and whether plain
    floating point gets it wrong: up to `wrong` of those and `right`
    others, in the order found."""
    out = []
    counts = [0, 0]
    for _ in range(200 * (wrong + right)):
        line, bad = candidate()
        if counts[bad] < (wrong if bad else right):
            counts[bad] += 1
            plain.add(kind, bad)
            out.append(line)
            if counts == [right, wrong]:
                break
    return out


# Grids and triples.


def grids(plain):
    out = []
    sydney = (151.2093, -33.8688)
    d = (7.3, 4.1)
    q = (sydney[0] - d[0], sydney[1] - d[1])
    r = (sydney[0] + 2 * d[0], sydney[1] + 2 * d[1])
    ux, uy = math.ulp(sydney[0]), math.ulp(sydney[1])
    specs = [
        ((0.5, 0.5), (U, U), (12.0, 12.0), (24.0, 24.0)),
        ((0.50000000000002531, 0.5000000000000171), (U, U), (17.300000000000001, 17.300000000000001), (24.00000000000005, 24.0000000000000517765)),
        ((sydney[0] - 32 * ux, sydney[1] - 32 * uy), (ux, uy), q, r),
    ]
    for p0, step, q, r in specs:
        out.append("grid " + " ".join(num(x) for x in (*p0, *step, *q, *r)))
        for j in range(64):
            row = []
            for i in range(64):
                px, py = p0[0] + step[0] * i, p0[1] + step[1] * j
                s = exact_orient(px, py, *q, *r)
                plain.add("grid", plain_orient(px, py, *q, *r) != s)
                row.append("+" if s > 0 else "-" if s < 0 else "0")
            out.append("signs " + "".join(row))
    return out


def on_line(rng, m):
    """An x with 51 bits or fewer, of a random magnitude, and m x, exact."""
    while True:
        e = rng.randint(-30, 8)
        x = rng.getrandbits(50) * 2.0 ** (e - 50) * rng.choice([1, -1])
        if F(m * x) == F(m) * F(x):
            return x, m * x


def near_point(rng):
    """A point in the longitude and latitude ranges, of a random magnitude."""
    scale = rng.choice([180.0, 10.0, 1.0, 1.0e-3])
    return rng.uniform(-scale, scale), rng.uniform(-scale / 2, scale / 2)


def triples(rng, plain):
    out = []
    for _ in range(110):
        a, b = near_point(rng), near_point(rng)
        t = rng.uniform(-1.0, 2.0)
        c = [a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1])]
        j = rng.randint(0, 1)
        c[j] = nudge(c[j], rng.randint(-2, 2))
        pts = [a, b, tuple(c)]
        rng.shuffle(pts)
        flat = [x for p in pts for x in p]
        s = exact_orient(*flat)
        plain.add("orient", plain_orient(*flat) != s)
        out.append("orient " + " ".join(num(x) for x in flat) + f" {s}")
    for _ in range(50):
        m = rng.choice([3.0, -5.0, 0.75, 1.5, -0.375])
        pts = [on_line(rng, m) for _ in range(3)]
        flat = [x for p in pts for x in p]
        s = exact_orient(*flat)
        assert s == 0
        plain.add("orient", plain_orient(*flat) != s)
        out.append("orient " + " ".join(num(x) for x in flat) + f" {s}")
    return out


# Point in polygon, winding, and points on edges; points are (lat, lon).


def star(rng, clat, clon, size):
    n = rng.randint(3, 8)
    angles = sorted(rng.uniform(0, 2 * math.pi) for _ in range(n))
    return [(clat + size * rng.uniform(0.3, 1) * math.sin(a), clon + size * rng.uniform(0.3, 1) * math.cos(a)) for a in angles]


def on_edge(a, b, t):
    return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))


def plain_locate(ring, lat, lon):
    """Point in polygon as floating point does it, the way Geodessa did:
    a ray north, the cross product of differences."""
    n = len(ring)
    crossings = 0
    for i in range(n):
        alat, alon = ring[i]
        blat, blon = ring[(i + 1) % n]
        x, s = lon - alon, blon - alon
        if x == 0 and alat == lat:
            return 2
        if s == 0:
            if x == 0 and (alat - lat) * (blat - lat) <= 0:
                return 2
            continue
        if (x < 0) != (x < s):
            if x == 0:
                above = sign(alat - lat)
            elif x == s:
                above = sign(blat - lat)
            else:
                d = (blat - alat) * x - s * (lat - alat)
                above = sign(d) if s > 0 else -sign(d)
            if above == 0:
                return 2
            if above > 0:
                crossings += 1
    return crossings & 1


def near_cases(rng, plain):
    out = []
    centers = [(-33.8688, 151.2093), (0.5, 179.9), (45.1, -0.3), (1.0e-3, 2.0e-3), (-80.25, -100.5), (10.0, 10.0)]
    for k, (clat, clon) in enumerate(centers * 2):
        size = abs(clat) * 0.01 + 1.0e-4 if k % 3 == 0 else 0.5 + k
        ring = star(rng, clat, clon, size)
        n = len(ring)

        def candidate():
            i = rng.randrange(n)
            lat, lon = on_edge(ring[i], ring[(i + 1) % n], rng.uniform(0.05, 0.95))
            dk = rng.randint(-1, 1)
            lat, lon = (nudge(lat, dk), lon) if rng.random() < 0.5 else (lat, nudge(lon, dk))
            want = planar_locate(ring, lat, lon)
            return f"at {want} {num(lat)} {num(lon)}", plain_locate(ring, lat, lon) != want

        out.append("ring " + " ".join(f"{num(a)} {num(b)}" for a, b in ring))
        out.extend(picked(candidate, "near", plain, 8, 20))
    return out


def area_sign(ring):
    total = F(0)
    for i in range(len(ring)):
        (ay, ax), (by, bx) = ring[i], ring[(i + 1) % len(ring)]
        total += F(ax) * F(by) - F(bx) * F(ay)
    return sign(total)


def plain_area_sign(ring):
    """Geodessa's shoelace formula, relative to the first position."""
    y0, x0 = ring[0]
    total = 0.0
    for i in range(1, len(ring) - 1):
        (ay, ax), (by, bx) = ring[i], ring[i + 1]
        total += (ax - x0) * (by - y0) - (bx - x0) * (ay - y0)
    return sign(total)


def wind_cases(rng, plain):
    out = []
    for k in range(90):
        if k % 3 == 0:
            m = rng.choice([3.0, -5.0, 0.75])
            pts = [on_line(rng, m) for _ in range(rng.randint(3, 6))]
            ring = [(y, x) for x, y in pts]
        else:
            a, b = near_point(rng), near_point(rng)
            ring = [(a[1], a[0]), (b[1], b[0])]
            for _ in range(rng.randint(1, 4)):
                t = rng.uniform(-0.5, 1.5)
                c = [a[1] + t * (b[1] - a[1]), a[0] + t * (b[0] - a[0])]
                j = rng.randint(0, 1)
                c[j] = nudge(c[j], rng.randint(-2, 2))
                ring.insert(rng.randint(1, len(ring)), tuple(c))
        closed = ring + [ring[0]]
        s = area_sign(closed)
        plain.add("wind", plain_area_sign(closed) != s)
        out.append(f"wind {s} " + " ".join(f"{num(a)} {num(b)}" for a, b in closed))
    return out


def on_segment(a, b, p):
    """Whether p is exactly on the segment from a to b; points (lat, lon)."""
    (ay, ax), (by, bx), (py, px) = [tuple(map(F, q)) for q in (a, b, p)]
    if (bx - ax) * (py - ay) != (by - ay) * (px - ax):
        return False
    return min(ax, bx) <= px <= max(ax, bx) and min(ay, by) <= py <= max(ay, by)


def plain_to_edge_zero(a, b, p):
    (ay, ax), (by, bx), (py, px) = a, b, p
    dx, dy, qx, qy = bx - ax, by - ay, px - ax, py - ay
    if qx * dx + qy * dy <= 0:
        return math.hypot(qx, qy) == 0
    if (px - bx) * dx + (py - by) * dy >= 0:
        return math.hypot(px - bx, py - by) == 0
    return abs(dx * qy - dy * qx) / math.hypot(dx, dy) == 0


def onedge_cases(rng, plain):
    out = []
    for k in range(120):
        if k % 2 == 0:
            m = rng.choice([3.0, -5.0, 0.75, 1.5])
            xs = sorted(on_line(rng, m)[0] for _ in range(3))
            a, p, b = [(m * x, x) for x in xs]
        else:
            a, b = near_point(rng), near_point(rng)
            a, b = (a[1], a[0]), (b[1], b[0])
            p = on_edge(a, b, rng.uniform(0.1, 0.9))
            j = rng.randint(0, 1)
            p = tuple(nudge(p[i], rng.randint(-1, 1)) if i == j else p[i] for i in range(2))
        want = int(on_segment(a, b, p))
        plain.add("onedge", plain_to_edge_zero(a, b, p) != bool(want))
        out.append(f"onedge {want} " + " ".join(num(x) for x in (*a, *b, *p)))
    return out


# Clipping, with boxes (s, w, n, e) and points (lat, lon).


def plain_visible(a, b, box):
    """Liang and Barsky's method in floating point, as Geodessa's was."""
    s, w, n, e = box
    dx, dy = b[1] - a[1], b[0] - a[0]
    t0, t1 = 0.0, 1.0
    for p, q in ((-dx, a[1] - w), (dx, e - a[1]), (-dy, a[0] - s), (dy, n - a[0])):
        if p == 0:
            if q < 0:
                return -1
            continue
        r = q / p
        if p < 0:
            if r > t1:
                return -1
            t0 = max(t0, r)
        else:
            if r < t0:
                return -1
            t1 = min(t1, r)
    return 2 * (t0 == 0) + (t1 == 1)


def clip_cases(rng, plain):
    def candidate():
        s, w = rng.uniform(-60, 60), rng.uniform(-170, 170)
        box = (s, w, s + rng.uniform(1.0e-3, 20), w + rng.uniform(1.0e-3, 20))
        corners = [(box[0], box[1]), (box[0], box[3]), (box[2], box[3]), (box[2], box[1])]
        if rng.random() < 0.7:
            # Through a corner, as rounding has it.
            c = rng.choice(corners)
            ang = rng.uniform(0, 2 * math.pi)
            d = (math.sin(ang) * rng.uniform(0.1, 5), math.cos(ang) * rng.uniform(0.1, 5))
            a = (c[0] - 1.3 * d[0], c[1] - 1.3 * d[1])
            b = (c[0] + 0.7 * d[0], c[1] + 0.7 * d[1])
        else:
            # Ending within ulps of a side.
            side = rng.randint(0, 3)
            t = rng.uniform(0, 1)
            lat = box[0] + t * (box[2] - box[0])
            lon = box[1] + t * (box[3] - box[1])
            a = {0: (lat, box[1]), 1: (lat, box[3]), 2: (box[0], lon), 3: (box[2], lon)}[side]
            j = 1 if side < 2 else 0
            a = tuple(nudge(a[i], rng.randint(-2, 2)) if i == j else a[i] for i in range(2))
            b = (a[0] + rng.uniform(-5, 5), a[1] + rng.uniform(-5, 5))
        if rng.random() < 0.5:
            a, b = b, a
        r = segment_range(a, b, box)
        want = -1 if r is None else 2 * (r[0] == 0) + (r[1] == 1)
        return f"clip {want} " + " ".join(num(x) for x in (*box, *a, *b)), plain_visible(a, b, box) != want

    return picked(candidate, "clip", plain, 60, 90)


def hole_cases(rng, plain):
    out = []
    for k in range(60):
        clat, clon = rng.uniform(-60, 60), rng.uniform(-170, 170)
        size = rng.choice([10.0, 1.0, 1.0e-4])
        ext = [(clat - size, clon - size), (clat - size, clon + size), (clat + size * rng.uniform(0.5, 1), clon + size * rng.uniform(-0.5, 0.5))]
        i = rng.randint(0, 2)
        a, b = ext[i], ext[(i + 1) % 3]
        v = on_edge(a, b, rng.uniform(0.3, 0.7))
        j = rng.randint(0, 1)
        v = tuple(nudge(v[q], rng.randint(-2, 2)) if q == j else v[q] for q in range(2))
        # Two more vertices near the centroid, clockwise or not.
        g = (math.fsum(p[0] for p in ext) / 3, math.fsum(p[1] for p in ext) / 3)
        hole = [v, (g[0] + size * 0.05, g[1]), (g[0], g[1] + size * 0.05)]
        want = int(planar_locate(ext, *v) == 0)
        out.append(f"holes {want}")
        for ring in (ext, hole):
            out.append("ring " + " ".join(f"{num(a)} {num(b)}" for a, b in ring + [ring[0]]))
    return out


def main():
    rng = random.Random(1997)
    plain = Plain()
    texts = {
        "orientationCaseText": grids(plain) + triples(rng, plain),
        "nearEdgeCaseText": near_cases(rng, plain) + hole_cases(rng, plain),
        "windCaseText": wind_cases(rng, plain) + onedge_cases(rng, plain),
        "clipEdgeCaseText": clip_cases(rng, plain),
    }
    summary = ", ".join(f"{kind} {bad} of {total}" for kind, (total, bad) in plain.counts.items())
    consts = "\n".join(
        f'''    let {name} = """
{chr(10).join(f'      "{line}' for line in lines)}
    ;
'''
        for name, lines in texts.items()
    )
    text = f"""# Orientation cases

Generated by scripts/orientation.py; don't edit. Cases within rounding
of lines, decided in exact rational arithmetic (see the script for
what each kind of line holds). Plain floating point, as Geodessa
computed these before, gets some of each kind wrong: {summary}.

{consts}"""
    CASES.write_text(text)
    count = sum(len(lines) for lines in texts.values())
    print(f"wrote {CASES.relative_to(ROOT)}: {count} lines; plain floating point wrong: {summary}")


if __name__ == "__main__":
    main()
