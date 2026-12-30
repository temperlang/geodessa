# /// script
# requires-python = ">=3.11"
# ///
"""Reference UTM, UPS, and MGRS cases, computed independently.

    uv run scripts/utm.py

Writes src/utm-cases.temper.md. GeographicLib's Python package has only
its geodesics, so these come from first principles instead, in 50-digit
decimal arithmetic, sharing no method with Geodessa's Krüger series:

- **Transverse Mercator** is the conformal map whose central meridian
  keeps its meridian distance. With `w = psi + i lambda` (isometric
  latitude and longitude, the Mercator plane), it's the meridian
  distance M continued analytically: `northing + i easting = k0
  M(phi(w))`, where the complex latitude `phi(w)` solves `psi(phi) = w`
  by Newton's method, and M is the elliptic integral of the second kind,
  by Carlson's R_F and R_D of complex arguments. The convergence and scale come from `dz/dw = a cos(phi) /
  sqrt(1 - e^2 sin(phi)^2)`, the convergence being minus its argument.
- **Polar stereographic** has a closed form (Snyder, *Map Projections:
  A Working Manual*, 1987, eqs. 15-9, 21-33, 21-34).
- **Zones, bands, and MGRS letters** follow NGA's definitions
  (NGA.SIG.0012_2.0.0_UTMUPS), written as plainly as possible: zones
  6 degrees wide from 180 W, with Norway's 32V and Svalbard's 31X, 33X,
  35X, and 37X; bands of 8 degrees (X 12) from C at 80 S; columns from
  three sets of eight letters, rows of twenty letters shifted by five
  in even zones; UPS's columns and rows from its own alphabets.
- **Which 100 km squares each band holds**, for checking MGRS strings,
  is found from the projection: a row is in a band where the band's
  bounding parallels cross that column.
"""

import random
from decimal import Decimal as D, getcontext, localcontext
from pathlib import Path

getcontext().prec = 50

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "src/utm-cases.temper.md"

PI = D("3.14159265358979323846264338327950288419716939937510582097494459230781640628")
ZERO, ONE, TWO = D(0), D(1), D(2)


def eps():
    """Small enough for the working precision."""
    return D(10) ** -(getcontext().prec - 5)

# Where Carlson's duplication stops: the expansion after it is good to
# TOL^6.
TOL = D(10) ** -9


# Real functions, by series.

def sin_cos(x):
    """sin and cos of a real x, reduced by multiples of 2 pi first."""
    x = x - (x / (2 * PI)).to_integral_value() * 2 * PI
    s, c, term, k = ZERO, ZERO, ONE, 0
    while True:
        if k % 2 == 0:
            c += term if k % 4 == 0 else -term
        else:
            s += term if k % 4 == 1 else -term
        k += 1
        term = term * x / k
        if abs(term) < eps() and k > 4:
            return s, c


def atan(x):
    if x < 0:
        return -atan(-x)
    if x > 1:
        return PI / 2 - atan(1 / x)
    # Halve the angle until small, then the series.
    halvings = 0
    while x > D("0.1"):
        x = x / (1 + (1 + x * x).sqrt())
        halvings += 1
    total, term, x2, k = ZERO, x, x * x, 1
    while abs(term) > eps():
        total += term / k
        term = -term * x2
        k += 2
    return total * 2**halvings


def atan2(y, x):
    if x > 0:
        return atan(y / x)
    if x < 0:
        return atan(y / x) + (PI if y >= 0 else -PI)
    return PI / 2 if y > 0 else -PI / 2 if y < 0 else ZERO


def atanh(x):
    return ((1 + x) / (1 - x)).ln() / 2


def deg(x):
    return x * PI / 180


# Complex numbers of Decimals.

class C:
    __slots__ = ("re", "im")

    def __init__(self, re, im=ZERO):
        self.re, self.im = D(re), D(im)

    def __add__(self, o):
        o = cx(o)
        return C(self.re + o.re, self.im + o.im)

    __radd__ = __add__

    def __sub__(self, o):
        o = cx(o)
        return C(self.re - o.re, self.im - o.im)

    def __rsub__(self, o):
        return cx(o) - self

    def __neg__(self):
        return C(-self.re, -self.im)

    def __mul__(self, o):
        o = cx(o)
        return C(self.re * o.re - self.im * o.im, self.re * o.im + self.im * o.re)

    __rmul__ = __mul__

    def __truediv__(self, o):
        o = cx(o)
        d = o.re * o.re + o.im * o.im
        return C((self.re * o.re + self.im * o.im) / d, (self.im * o.re - self.re * o.im) / d)

    def __rtruediv__(self, o):
        return cx(o) / self

    def abs(self):
        return (self.re * self.re + self.im * self.im).sqrt()

    def arg(self):
        return atan2(self.im, self.re)


def cx(v):
    return v if isinstance(v, C) else C(v)


def csqrt(z):
    r = z.abs()
    re = max(ZERO, (r + z.re) / 2).sqrt()
    im = max(ZERO, (r - z.re) / 2).sqrt()
    return C(re, im if z.im >= 0 else -im)


def clog(z):
    return C(z.abs().ln(), z.arg())


def cexp(z):
    s, c = sin_cos(z.im)
    m = z.re.exp()
    return C(m * c, m * s)


def csin(z):
    s, c = sin_cos(z.re)
    ep, em = z.im.exp(), (-z.im).exp()
    return C(s * (ep + em) / 2, c * (ep - em) / 2)


def ccos(z):
    s, c = sin_cos(z.re)
    ep, em = z.im.exp(), (-z.im).exp()
    return C(c * (ep + em) / 2, -s * (ep - em) / 2)


def catanh(z):
    return (clog(1 + z) - clog(1 - z)) / 2


def ctanh(z):
    e = cexp(2 * z)
    return (e - 1) / (e + 1)


def casin(z):
    # -i log(i z + sqrt(1 - z^2))
    iz = C(-z.im, z.re)
    l = clog(iz + csqrt(1 - z * z))
    return C(l.im, -l.re)


# Carlson's symmetric elliptic integrals, by duplication, for complex
# arguments near the positive real axis.

def rf(x, y, z):
    while max((x - y).abs(), (y - z).abs(), (z - x).abs()) > TOL * x.abs():
        sx, sy, sz = csqrt(x), csqrt(y), csqrt(z)
        lam = sx * sy + sy * sz + sz * sx
        x, y, z = (x + lam) / 4, (y + lam) / 4, (z + lam) / 4
    # Carlson's fifth-order expansion about the mean, its error of order
    # TOL^6.
    a = (x + y + z) / 3
    xx, yy = 1 - x / a, 1 - y / a
    zz = -(xx + yy)
    e2, e3 = xx * yy - zz * zz, xx * yy * zz
    return (1 - e2 / 10 + e3 / 14 + e2 * e2 / 24 - 3 * e2 * e3 / 44) / csqrt(a)


def rd(x, y, z):
    total, mul = C(0), ONE
    while max((x - y).abs(), (y - z).abs(), (z - x).abs()) > TOL * x.abs():
        sx, sy, sz = csqrt(x), csqrt(y), csqrt(z)
        lam = sx * sy + sy * sz + sz * sx
        total = total + 1 / (mul * sz * (z + lam))
        mul *= 4
        x, y, z = (x + lam) / 4, (y + lam) / 4, (z + lam) / 4
    a = (x + y + 3 * z) / 5
    xx, yy = 1 - x / a, 1 - y / a
    zz = -(xx + yy) / 3
    e2 = xx * yy - 6 * zz * zz
    e3 = (3 * xx * yy - 8 * zz * zz) * zz
    e4 = 3 * (xx * yy - zz * zz) * zz * zz
    e5 = xx * yy * zz * zz * zz
    series = (1 - 3 * e2 / 14 + e3 / 6 + 9 * e2 * e2 / 88 - 3 * e4 / 22
              - 9 * e2 * e3 / 52 + 3 * e5 / 26)
    return 3 * total + series / (mul * a * csqrt(a))


# Transverse Mercator, by the analytic continuation of the meridian
# distance.

class Ellipsoid:
    def __init__(self, a, f):
        self.a, self.f = D(a), D(f)
        self.e2 = self.f * (2 - self.f)
        self.e = self.e2.sqrt()


def psi_of(phi, e):
    s = csin(phi)
    return catanh(s) - e * catanh(e * s)


def tm_forward(ell, k0, lat, dlon):
    """Northing, easting, convergence (degrees), and scale."""
    e, e2, a = ell.e, ell.e2, ell.a
    phi = deg(D(lat))
    sphi, cphi = sin_cos(phi)
    psi = atanh(sphi) - e * atanh(e * sphi)
    w = C(psi, deg(D(dlon)))
    # The conformal map's complex latitude: psi(phi_c) = w, by Newton's
    # method from the sphere's answer.
    pc = casin(ctanh(w))
    for _ in range(100):
        s, c = csin(pc), ccos(pc)
        d = (1 - e2) / ((1 - e2 * s * s) * c)
        step = (psi_of(pc, e) - w) / d
        pc = pc - step
        if step.abs() < eps():
            break
    s, c = csin(pc), ccos(pc)
    dd = 1 - e2 * s * s
    # M = a (E(phi, e) - e^2 s c / sqrt(1 - e^2 s^2)), with the incomplete
    # elliptic integral E = s R_F(c^2, dd, 1) - e^2 s^3 R_D(c^2, dd, 1) / 3.
    ee = s * rf(c * c, dd, C(1)) - e2 / 3 * s * s * s * rd(c * c, dd, C(1))
    m = a * (ee - e2 * s * c / csqrt(dd))
    deriv = a * c / csqrt(dd)
    k = k0 * deriv.abs() / (a * cphi / (1 - e2 * sphi * sphi).sqrt())
    gamma = -deriv.arg() * 180 / PI
    return D(k0) * m.re, D(k0) * m.im, gamma, k


def tm_easting(ell, k0, lat, x, guess):
    """The longitude from the central meridian where a parallel reaches
    easting x (meters from the central meridian), by Newton's method in
    floats, for the band checks."""
    lon = guess
    for _ in range(50):
        _, x1, _, _ = tm_forward(ell, k0, lat, lon)
        _, x2, _, _ = tm_forward(ell, k0, lat, lon + 1e-4)
        step = float(D(x) - x1) / (float(x2 - x1) / 1e-4)
        lon += step
        if abs(step) < 1e-10:
            break
    return lon


# Polar stereographic, Snyder's closed form.

def ps_forward(ell, k0, north, lat, lon):
    e, a = ell.e, ell.a
    phi = deg(D(lat) if north else -D(lat))
    s, c = sin_cos(phi)
    sl, cl = sin_cos(deg(D(lon)))
    if abs(D(lat)) == 90:
        t = ZERO
    else:
        t = sin_cos(PI / 4 - phi / 2)
        t = t[0] / t[1] / (((1 - e * s) / (1 + e * s)) ** (e / 2))
    rho = 2 * a * D(k0) * t / (((1 + e) ** (1 + e)) * ((1 - e) ** (1 - e))).sqrt()
    k = D(k0) if t == 0 else rho * (1 - ell.e2 * s * s).sqrt() / (a * c)
    x = rho * sl
    y = -rho * cl if north else rho * cl
    gamma = D(lon) if north else -D(lon)
    return x, y, gamma, k


WGS84 = Ellipsoid(6378137, D(1) / D("298.257223563"))
UTM_K0 = D("0.9996")
UPS_K0 = D("0.994")
TILE = 100000


# Zones and bands, as NGA defines them.

def utm_zone(lat, lon):
    """The standard zone of a point from 80 S to 84 N."""
    lon = (lon + 180) % 360 - 180
    zone = int((lon + 180) // 6) + 1
    if 56 <= lat < 64 and 3 <= lon < 12:
        zone = 32
    if 72 <= lat < 84 and 0 <= lon < 42:
        zone = 31 if lon < 9 else 33 if lon < 21 else 35 if lon < 33 else 37
    return zone


BANDS = "CDEFGHJKLMNPQRSTUVWX"


def band_of(lat):
    """The band letter's index, 0 for C (80 S to 72 S) to 19 for X (72 N
    to 84 N)."""
    return min(19, int((lat + 80) // 8))


def band_bounds(i):
    return -80 + 8 * i, (84 if i == 19 else -72 + 8 * i)


COLUMN_SETS = ["ABCDEFGH", "JKLMNPQR", "STUVWXYZ"]
ROWS = "ABCDEFGHJKLMNPQRSTUV"
UPS_COLUMNS = "ABCFGHJKLPQRSTUXYZ"
UPS_ROWS = "ABCDEFGHJKLMNPQRSTUVWXYZ"


def mgrs_letters(zone, north, x, y, lat, precision):
    """The grid zone designator and 100 km square letters."""
    xh, yh = int(x // TILE), int(y // TILE)
    if zone > 0:
        # On the equator, even given in the south (at northing 10,000 km),
        # the square north of it holds it: band N.
        band = BANDS[band_of(lat)]
        head = f"{zone:02d}{band}"
        if precision < 0:
            return head
        return (head
                + COLUMN_SETS[(zone - 1) % 3][xh - 1]
                + ROWS[(yh + (5 if zone % 2 == 0 else 0)) % 20])
    east = xh >= 20
    band = "YZ"[east] if north else "AB"[east]
    if precision < 0:
        return band
    return band + UPS_COLUMNS[(xh - 20) % 18] + UPS_ROWS[yh - (13 if north else 8)]


def digits(v, precision):
    """The square's digits of an easting or northing, truncated."""
    unit = D(10) ** (5 - precision)
    n = int((v % TILE) // unit)
    return f"{n:0{precision}d}" if precision > 0 else ""


def near_cut(v, precision, margin=D("5e-8")):
    """Whether v is within the margin of a truncation boundary, where a
    double's rounding could go either way."""
    unit = D(10) ** (5 - precision)
    r = v % unit
    return r < margin or unit - r < margin


def utm_ups(lat, lon):
    """Zone, north, easting, northing, convergence, scale. The sign
    bit of the latitude picks the hemisphere, so -0.0 is south."""
    north = not str(lat).startswith("-")
    if -80 <= lat < 84:
        zone = utm_zone(lat, lon)
        lon0 = 6 * zone - 183
        dlon = (D(lon) - lon0 + 540) % 360 - 180
        y, x, g, k = tm_forward(WGS84, UTM_K0, lat, dlon)
        return zone, north, x + 500000, y + (0 if north else 10000000), g, k
    x, y, g, k = ps_forward(WGS84, UPS_K0, north, lat, lon)
    return 0, north, x + 2000000, y + 2000000, g, k


# Rows each band holds, column by column.

def band_rows(band, col):
    """The lowest and highest rows (100 km, from the equator, negative in
    the south) that the band's area within column col (0 to 7, easting
    100 km to 900 km) reaches."""
    lo_lat, hi_lat = band_bounds(band)
    with localcontext() as ctx:
        ctx.prec = 25
        return band_rows_at(lo_lat, hi_lat, col)


def band_rows_at(lo_lat, hi_lat, col):
    ys = []
    for lat in (lo_lat, hi_lat):
        for x in ((col + 1) * TILE - 500000, (col + 2) * TILE - 500000):
            guess = x / 111000 / max(0.1, float(sin_cos(deg(D(lat)))[1]))
            dlon = tm_easting(WGS84, UTM_K0, lat, x, guess)
            y, _, _, _ = tm_forward(WGS84, UTM_K0, lat, dlon)
            ys.append(float(y))
    lo, hi = min(ys), max(ys)
    return int(lo // TILE), int(-(-hi // TILE)) - 1


# Formatting.

def num(x):
    s = repr(float(x))
    return s if ("e" in s or "." in s) else s + ".0"


def tm_samples(rng, n, max_dlon, lat_max):
    out = []
    while len(out) < n:
        lat = round(rng.uniform(-lat_max, lat_max), 9)
        dlon = round(rng.uniform(-max_dlon, max_dlon), 9)
        out.append((lat, dlon))
    return out


def tm_group(name, ell, k0, points, max_x):
    rows = []
    for lat, dlon in points:
        y, x, g, k = tm_forward(ell, k0, lat, dlon)
        if abs(x) > max_x:
            continue
        rows.append(f"        [{num(lat)}, {num(dlon)}, {num(x)}, {num(y)}, {num(g)}, {num(k)}],")
    return [f"    let {name}: List<List<Float64>> = ["] + rows + ["    ];", ""]


def main():
    rng = random.Random(20261230)
    out = [
        "# UTM, UPS, and MGRS cases",
        "",
        "Generated by `uv run scripts/utm.py`, from first principles in",
        "50-digit arithmetic, independently of Geodessa's series; don't edit.",
        "",
        "The cases are plain lists, so that none of them ships in the library's",
        "code.",
        "",
        "Transverse Mercator: each case is lat, the longitude from the",
        "central meridian, x (easting from the central meridian), y",
        "(northing from the equator), the convergence, and the scale. On WGS84",
        "with UTM's `k0`, 0.9996, within 510 km of the central meridian, then",
        "out to 3,900 km; and on an ellipsoid with a = 6,400 km, f = 1/100, and",
        "`k0` = 1.",
        "",
    ]
    fixed = [(0.0, 0.0), (0.0, 3.0), (45.0, 0.0), (45.0, 3.0), (-45.0, -3.0), (84.0, 3.0),
             (-80.0, -3.0), (89.9, 7.0), (1e-9, 1e-9), (30.0, 9.0), (-10.0, 8.0), (72.0, 6.0)]
    utm_pts = fixed + tm_samples(rng, 400, 9.0, 84.0)
    out += tm_group("tmUtmCases", WGS84, UTM_K0, utm_pts, 510000)
    # Far from the central meridian, up to 3,900 km, where Krüger's
    # sixth-order series still gives about 5 nm (Karney, 2011).
    far = [(0.0, 34.0), (20.0, 30.0), (60.0, 60.0), (80.0, 80.0), (-70.0, -75.0)]
    far += tm_samples(rng, 200, 89.0, 89.0)
    out += tm_group("tmFarCases", WGS84, UTM_K0, far, 3900000)
    flat = Ellipsoid(6400000, D(0.01))
    # The series' error grows as n^7: about 6 nm here, and 0.7 µm at
    # f = 1/50.
    out += tm_group("tmFlatCases", flat, D(1), tm_samples(rng, 100, 9.0, 85.0), 1000000)

    out += [
        "Polar stereographic, on WGS84 with UPS's `k0`, 0.994, no false origin:",
        "north (1) or south (0), lat, lon, x, y, the convergence, and the scale.",
        "",
        "    let polarCases: List<List<Float64>> = [",
    ]
    ups_pts = [(1, 90.0, 0.0), (0, -90.0, 0.0), (1, 84.0, 0.0), (1, 84.0, 90.0), (1, 70.0, -135.0),
               (0, -80.0, 180.0), (0, -80.0, -45.0), (1, 89.999999, 33.0), (0, -60.0, 10.0),
               (1, 87.0, -180.0)]
    for _ in range(120):
        north = rng.random() < 0.5
        lat = round(rng.uniform(60, 90), 9) * (1 if north else -1)
        ups_pts.append((int(north), lat, round(rng.uniform(-180, 180), 9)))
    for north, lat, lon in ups_pts:
        x, y, g, k = ps_forward(WGS84, UPS_K0, bool(north), lat, lon)
        out.append(f"      [{north}.0, {num(lat)}, {num(lon)}, {num(x)}, {num(y)}, {num(g)}, {num(k)}],")
    out += ["    ];", ""]

    # UTM/UPS with the standard zones.
    out += [
        "UTM and UPS on WGS84, by the standard zones: lat, lon, the zone (0",
        "for UPS), north (1) or south (0), easting, northing, the",
        "convergence, and the scale. Zone and band edges, Norway's and",
        "Svalbard's zones, the limits at 80 S and 84 N, the poles, and the",
        "antimeridian, then random points.",
        "",
        "    let utmUpsCases: List<List<Float64>> = [",
    ]
    edges = [
        (0.0, 0.0), (-0.0, 0.0), (1e-10, 3.0), (-1e-10, 3.0), (-80.0, 0.0), (-80.000001, 0.0),
        (83.999999, 0.0), (84.0, 0.0), (90.0, 0.0), (-90.0, 0.0), (0.0, 180.0), (0.0, -180.0),
        (10.0, 179.999999), (10.0, -179.999999), (45.0, -180.0), (45.0, 5.999999), (45.0, 6.0),
        # Norway: 32V from 3 E, 56 N to 64 N.
        (56.0, 3.0), (55.999999, 3.0), (63.999999, 3.0), (64.0, 3.0), (60.0, 2.999999),
        (60.0, 11.999999), (60.0, 12.0), (60.0, 7.5),
        # Svalbard: 31X, 33X, 35X, 37X, 72 N to 84 N.
        (72.0, 0.0), (71.999999, 8.0), (72.0, 8.999999), (72.0, 9.0), (78.0, 15.0),
        (78.0, 20.999999), (78.0, 21.0), (78.0, 32.999999), (78.0, 33.0), (78.0, 41.999999),
        (78.0, 42.0), (78.0, -0.000001), (83.5, 40.0),
        # Band edges.
        (-72.0, 100.0), (-8.0, -60.0), (8.0, 120.0), (56.0, -100.0), (72.0, -100.0),
    ]
    for _ in range(150):
        lat = round(rng.uniform(-90, 90), 9)
        edges.append((lat, round(rng.uniform(-180, 180), 9)))
    for lat, lon in edges:
        zone, north, x, y, g, k = utm_ups(lat, lon)
        out.append(f"      [{num(lat)}, {num(lon)}, {zone}.0, {int(north)}.0, {num(x)}, {num(y)}, {num(g)}, {num(k)}],")
    out += ["    ];", ""]

    # MGRS strings from points.
    out += [
        "MGRS strings from points, at each precision from 0 (100 km squares)",
        "to 5 (1 m), 8 (1 mm), and 11 (1 µm), and -1 (the grid zone only): lat,",
        "lon, and precision, and the strings in the same order.",
        "Points within a hair of a digit's boundary are left out, where a",
        "double's rounding could go either way.",
        "",
    ]
    points, texts = [], []
    mpts = [(0.0, 0.0), (60.0, 5.0), (78.0, 15.0), (-80.0, 0.0), (83.99, 40.0), (85.0, 0.0),
            (-85.0, 90.0), (90.0, 0.0), (-90.0, 0.0), (89.0, -90.0), (33.3, 44.4), (-33.8688, 151.2093),
            (51.4778, -0.0015), (64.0, -21.9), (-0.0, -180.0)]
    for _ in range(80):
        mpts.append((round(rng.uniform(-90, 90), 9), round(rng.uniform(-180, 180), 9)))
    for lat, lon in mpts:
        zone, north, x, y, _, _ = utm_ups(lat, lon)
        for p in (-1, 0, 1, 2, 3, 4, 5, 8, 11):
            if p >= 0 and (near_cut(x, p) or near_cut(y, p)):
                continue
            text = mgrs_letters(zone, north, x, y, lat, p) + digits(x, p) + digits(y, p)
            points.append(f"      [{num(lat)}, {num(lon)}, {p}.0],")
            texts.append(f'      "{text}",')
    out += ["    let mgrsPoints: List<List<Float64>> = ["] + points + ["    ];", ""]
    out += ["    let mgrsTexts: List<String> = ["] + texts + ["    ];", ""]

    # Band rows.
    out += [
        "The 100 km rows each UTM band reaches in each column: band (0 for C to",
        "19 for X), column (0 to 7, eastings from 100 km), and the lowest and",
        "highest rows, in 100 km from the equator (negative south of it).",
        "",
        "    let bandRows: List<List<Int>> = [",
    ]
    for band in range(20):
        for col in range(8):
            lo, hi = band_rows(band, col)
            out.append(f"      [{band}, {col}, {lo}, {hi}],")
    out += ["    ];"]
    CASES.write_text("\n".join(out) + "\n")


if __name__ == "__main__":
    main()
