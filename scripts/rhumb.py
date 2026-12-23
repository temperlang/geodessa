# /// script
# requires-python = ">=3.11"
# ///
"""Reference rhumb lines, by numerical integration.

    uv run scripts/rhumb.py

Writes src/rhumb-cases.temper.md: rhumb lines on several ellipsoids,
from the Earth to very flattened and very prolate ones, computed
independently of Geodessa's elliptic integrals and divided differences.

A rhumb line keeps a constant azimuth `alpha`. Along it, the isometric
latitude psi changes as the longitude does, `dlambda = tan(alpha) dpsi`,
and the meridian distance mu as the length does, `dmu = cos(alpha) ds`.
So the azimuth is `atan2(dlambda, dpsi)` and the length
`hypot(dlambda, dpsi) * dmu / dpsi`. Here both `dmu` and `dpsi` are
integrals over the latitude interval, of the meridian radius M and of
M / (N cos(phi)), by adaptive Gauss-Legendre quadrature with exactly
summed panels, so even nearly east-west lines, where both are tiny,
keep full precision. A line ending at a pole has length |dmu|.

The direct cases are the same lines, from point 1, its azimuth, and
its length, plus lines long enough to cross a pole, whose end latitude
is reflected through the pole and whose longitude is NaN, as in
GeographicLib's Rhumb class.
"""

import math
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "src/rhumb-cases.temper.md"


def legendre_nodes(n):
    """Gauss-Legendre nodes and weights on [-1, 1], by Newton's method."""
    nodes = []
    for i in range(1, n + 1):
        x = math.cos(math.pi * (i - 0.25) / (n + 0.5))
        for _ in range(100):
            p0, p1 = 1.0, x
            for k in range(2, n + 1):
                p0, p1 = p1, ((2 * k - 1) * x * p1 - (k - 1) * p0) / k
            dp = n * (x * p1 - p0) / (x * x - 1)
            dx = p1 / dp
            x -= dx
            if abs(dx) < 1e-17:
                break
        nodes.append((x, 2 / ((1 - x * x) * dp * dp)))
    return nodes


NODES = legendre_nodes(20)


def gauss(f, a, b):
    m, h = (a + b) / 2, (b - a) / 2
    return h * math.fsum(w * f(m + h * x) for x, w in NODES)


def integrate(f, a, b, depth=0):
    """Adaptive: split until the halves agree with the whole."""
    whole = gauss(f, a, b)
    mid = (a + b) / 2
    left, right = gauss(f, a, mid), gauss(f, mid, b)
    if depth > 30 or abs(left + right - whole) <= 1e-15 * abs(whole):
        return left + right
    return integrate(f, a, mid, depth + 1) + integrate(f, mid, b, depth + 1)


class Ellipsoid:
    def __init__(self, name, a, f):
        self.name, self.a, self.f = name, a, f
        self.e2 = f * (2 - f)

    def meridian_radius(self, phi):
        return self.a * (1 - self.e2) / (1 - self.e2 * math.sin(phi) ** 2) ** 1.5

    def dpsi(self, phi):
        s = math.sin(phi)
        return (1 - self.e2) / ((1 - self.e2 * s * s) * math.cos(phi))

    def parallel_radius(self, phi):
        return self.a * math.cos(phi) / math.sqrt(1 - self.e2 * math.sin(phi) ** 2)

    def mu(self, phi1, phi2):
        return integrate(self.meridian_radius, phi1, phi2)

    def quarter(self):
        return self.mu(0.0, math.pi / 2)

    def inverse(self, lat1, lon1, lat2, lon2):
        lon12 = (lon2 - lon1 + 180) % 360 - 180
        if lon12 == -180 and lon2 - lon1 > 0:
            lon12 = 180.0
        phi1, phi2 = math.radians(lat1), math.radians(lat2)
        dmu = self.mu(phi1, phi2)
        if abs(lat1) == 90 or abs(lat2) == 90:
            azi = 0.0 if lat2 > lat1 else 180.0
            return azi, abs(dmu)
        dlam = math.radians(lon12)
        if lat1 == lat2:
            azi = 90.0 if lon12 > 0 else -90.0
            return azi, abs(dlam) * self.parallel_radius(phi1)
        dpsi = integrate(self.dpsi, phi1, phi2)
        azi = math.degrees(math.atan2(dlam, dpsi))
        return azi, math.hypot(dlam, dpsi) * dmu / dpsi

    def reflect(self, lat1, azi, s):
        """The latitude reached past a pole, in rectifying degrees reduced."""
        q = self.quarter()
        mu1 = self.mu(0.0, math.radians(lat1)) * 90 / q
        mu2 = mu1 + s * math.cos(math.radians(azi)) * 90 / q
        mu2 = math.remainder(mu2, 360)
        if abs(mu2) > 90:
            mu2 = math.remainder(180 - mu2, 360)
        # Invert the meridian distance by Newton's method on the integral.
        target = mu2 * q / 90
        phi = math.radians(mu2)
        for _ in range(20):
            phi -= (self.mu(0.0, phi) - target) / self.meridian_radius(phi)
        return math.degrees(phi)


ELLIPSOIDS = [
    Ellipsoid("wgs84", 6378137.0, 1 / 298.257223563),
    Ellipsoid("saturn", 60268000.0, (60268000.0 - 54364000.0) / 60268000.0),
    Ellipsoid("flat2", 6378137.0, 0.5),
    Ellipsoid("prolate50", 6.4e6, -1 / 50),
    Ellipsoid("prolate1", 6378137.0, -1.0),
]


def num(x):
    if math.isnan(x):
        return "NaN"
    s = repr(float(x))
    return s if ("e" in s or "." in s) else s + ".0"


def cases(e, rng):
    out = []
    pts = [
        (40.6, -73.8, 49.01666667, 2.55),
        (10.0, 0.0, 10.0, 170.0),
        (-30.0, 170.0, -30.0, -170.0),
        (45.0, 10.0, 45.000000001, 100.0),
        (-60.0, 0.0, -60.0 + 1e-12, -150.0),
        (0.0, 0.0, 0.0, 179.0),
        (20.0, 5.0, 70.0, 5.0),
        (-80.0, 30.0, 85.0, 30.0),
        (89.0, 0.0, -89.0, 180.0),
        (0.0, 0.0, 90.0, 0.0),
        (-90.0, 0.0, 30.0, 40.0),
        (60.0, 179.5, 60.5, -179.5),
    ]
    for _ in range(12):
        pts.append((rng.uniform(-89.5, 89.5), rng.uniform(-180, 180),
                    rng.uniform(-89.5, 89.5), rng.uniform(-180, 180)))
    for lat1, lon1, lat2, lon2 in pts:
        lat1, lon1, lat2, lon2 = (round(v, 12) if abs(v) > 1e-6 else v for v in (lat1, lon1, lat2, lon2))
        azi, s = e.inverse(lat1, lon1, lat2, lon2)
        out.append((lat1, lon1, lat2, lon2, azi, s))
    return out


def pole_cases(e):
    """Lines crossing a pole: lat1, azi, s, and lat2 past the pole."""
    q = e.quarter()
    out = []
    for lat1, azi, s in [(80.0, 10.0, 3.0 * q / 9.0), (-70.0, 170.0, q), (0.0, 5.0, 3.5 * q)]:
        out.append((lat1, azi, s, e.reflect(lat1, azi, s)))
    return out


def main():
    rng = random.Random(20261223)
    lines = [
        "# Rhumb line cases",
        "",
        "Generated by `uv run scripts/rhumb.py`, by numerical integration,",
        "independently of Geodessa's rhumb lines; don't edit by hand. Each",
        "inverse case is lat1, lon1, lat2, lon2, azi12, s12; each pole case",
        "lat1, azi12, s12, and lat2 past the pole, where lon2 is NaN.",
        "",
        "    class RhumbCases(",
        "      public name: String,",
        "      public ellipsoid: Ellipsoid,",
        "      public lines: List<List<Float64>>,",
        "      public poles: List<List<Float64>>,",
        "    ) {}",
        "",
        "    let rhumbCases: List<RhumbCases> = [",
    ]
    for e in ELLIPSOIDS:
        lines.append(f'      new RhumbCases("{e.name}", Ellipsoid.fromFlattening({num(e.a)}, {num(e.f)}) orelse panic(), [')
        for c in cases(e, rng):
            lines.append("        [" + ", ".join(num(v) for v in c) + "],")
        lines.append("      ], [")
        for c in pole_cases(e):
            lines.append("        [" + ", ".join(num(v) for v in c) + "],")
        lines.append("      ]),")
    lines.append("    ];")
    CASES.write_text("\n".join(lines) + "\n")


if __name__ == "__main__":
    main()
