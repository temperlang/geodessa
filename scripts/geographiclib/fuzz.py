# /// script
# requires-python = ">=3.11"
# ///
"""Geodessa's Python output against GeographicLib's C++, run by check.py.

    python fuzz.py TEMPER_OUT DRIVER [SEED]

DRIVER is driver.cpp built against GeographicLib. Prints the largest
differences and the mismatches; see check.py.
"""
import math, random, subprocess, sys
OUT = sys.argv[1]
for d in ("geodessa", "std", "temper-core"):
    sys.path.insert(0, f"{OUT}/py/{d}")
import geodessa.geodessa as g

DRV = sys.argv[2]
def gl(lines):
    r = subprocess.run([DRV], input="\n".join(lines) + "\n", capture_output=True, text=True, check=True)
    return r.stdout.splitlines()

def try_(f):
    try:
        return f()
    except Exception as e:  # noqa
        return e

rng = random.Random(int(sys.argv[3]) if len(sys.argv) > 3 else 1)
WA, WF = 6378137.0, 1 / 298.257223563
report = []

# 1. TM, three ellipsoids.
for a, f, k0, lim in ((WA, WF, 0.9996, 1e-9), (6.4e6, 1 / 150, 0.9996, 1e-9), (6.4e6, -1 / 25, 0.9996, 1e-8)):
    ell = g.wgs84 if f == WF else g.Ellipsoid.from_flattening(a, f)
    tm = g.TransverseMercator(ell, k0)
    pts = [(rng.uniform(-90, 90), rng.uniform(-180, 180), rng.uniform(-180, 180)) for _ in range(4000)]
    pts += [(rng.choice([0.0, -0.0, 90.0, -90.0, 89.9999999, 1e-300]), rng.choice([0.0, 90.0, -90.0, 180.0, 1e-12]), 0.0) for _ in range(200)]
    res = gl([f"tm {a!r} {f!r} {k0!r} {lon0!r} {lat!r} {lon!r}" for lat, lon, lon0 in pts])
    mx = [0.0] * 4
    worst = []
    for (lat, lon, lon0), line in zip(pts, res):
        x, y, gam, k = map(float, line.split())
        p = try_(lambda: tm.forward(lon0, g.LatLon(lat, lon)))
        if isinstance(p, Exception):
            report.append(f"TM forward raised {p!r} at {lat!r} {lon!r} {lon0!r}; GL {line}")
            continue
        sc = max(1.0, math.hypot(x, y))
        d = [abs(p.map.x - x) / sc, abs(p.map.y - y) / sc, abs(((p.convergence - gam) + 180) % 360 - 180), abs(p.scale - k) / max(1.0, abs(k))]
        if max(d[0], d[1]) * 6.4e6 > 1e-8 or d[3] > 1e-14:
            worst.append((max(d[0], d[1], d[3]), lat, lon, lon0, line, p.map.x, p.map.y, p.scale))
        if any(math.isnan(v) for v in d):
            if not (math.isnan(x) and math.isnan(p.map.x)):
                report.append(f"TM nan mismatch {lat} {lon} {lon0}: {line} vs {p.map.x} {p.map.y}")
            continue
        mx = [max(m, v) for m, v in zip(mx, d)]
    worst.sort(reverse=True)
    for w in worst[:6]: report.append(f"  TM worst f={f:.4g}: {w}")
    report.append(f"  TM f={f:.4g}: {len(worst)} beyond 10 nm-equivalent")
    # Only within 90 deg of CM checks reverse sensibly; reverse from GL's own forward output.
    rev = [(lon0, float(l.split()[0]), float(l.split()[1])) for (lat, lon, lon0), l in zip(pts, res) if "nan" not in l]
    rres = gl([f"tmr {a!r} {f!r} {k0!r} {lon0!r} {x!r} {y!r}" for lon0, x, y in rev])
    rmx = [0.0] * 4
    for (lon0, x, y), line in zip(rev, rres):
        la, lo, gam, k = map(float, line.split())
        p = try_(lambda: g.TransverseMercator(ell, k0).reverse(lon0, g.MapPoint(x, y)))
        if isinstance(p, Exception):
            report.append(f"TM reverse raised {p!r} at {x!r} {y!r}; GL {line}")
            continue
        if abs(la) > 89.9999:  # longitude arbitrary near pole
            d = [abs(p.point.lat - la), 0, 0, abs(p.scale - k)]
        else:
            d = [abs(p.point.lat - la), abs(((p.point.lon - lo) + 180) % 360 - 180), abs(((p.convergence - gam) + 180) % 360 - 180), abs(p.scale - k)]
        d[3] /= max(1.0, abs(k))
        rmx = [max(m, v) for m, v in zip(rmx, d)]
    report.append(f"TM f={f:.5g}: fwd max dx {mx[0]:.3g} dy {mx[1]:.3g} dgam {mx[2]:.3g} dk {mx[3]:.3g}; rev dlat {rmx[0]:.3g} dlon {rmx[1]:.3g} dgam {rmx[2]:.3g} dk {rmx[3]:.3g}")

# 2. PS.
ps = g.wgs84.polar_stereographic(0.994)
pts = [(rng.choice([0, 1]), rng.uniform(-90, 90), rng.uniform(-180, 180)) for _ in range(3000)]
res = gl([f"ps {WA!r} {WF!r} 0.994 {n} {lat!r} {lon!r}" for n, lat, lon in pts])
mx = 0.0
for (n, lat, lon), line in zip(pts, res):
    x, y, gam, k = map(float, line.split())
    p = ps.forward(n == 1, g.LatLon(lat, lon))
    rel = max(abs(p.map.x - x), abs(p.map.y - y)) / max(1.0, math.hypot(x, y)) * 1e7
    mx = max(mx, rel, abs(p.scale - k) / k, abs(((p.convergence - gam) + 180) % 360 - 180))
report.append(f"PS fwd max (pos rel*1e7, k rel, gam) {mx:.3g}")

# 3. UTM forward: standard zone and forced, statuses and values.
def ups_pt():
    return (rng.choice([1, -1]) * rng.uniform(60, 90), rng.uniform(-180, 180))
pts = []
for _ in range(6000):
    kind = rng.random()
    if kind < 0.4:
        lat, lon = rng.uniform(-90, 90), rng.uniform(-200, 200)
    elif kind < 0.6:
        lat, lon = ups_pt()
    else:
        # Near band/zone edges.
        lat = rng.choice([-80, -72, 0, 56, 64, 72, 84, -0.0]) + rng.choice([0, 1e-9, -1e-9, 1e-13, -1e-13, 0.5, -0.5])
        lon = rng.choice([-180, 0, 3, 6, 9, 12, 21, 33, 42, 180]) + rng.choice([0, 1e-9, -1e-9, 1e-13, -1e-13])
    zone = rng.choice([-1, -1, -1, -2, 0, rng.randint(1, 60), 31, 32, 30])
    pts.append((lat, lon, zone, rng.choice([0, 1])))
res = gl([f"utm {lat!r} {lon!r} {z} {m}" for lat, lon, z, m in pts])
bad = 0; mxd = 0.0
for (lat, lon, z, m), line in zip(pts, res):
    r = try_(lambda: g._project_utm_ups(g.LatLon(lat, lon), z, m == 1))
    if line.startswith("ERR"):
        if not isinstance(r, Exception):
            bad += 1
            if bad < 15: report.append(f"UTM fwd GL error, Geodessa ok: {lat!r} {lon!r} z{z} m{m}: {line} / {r.utm_ups}")
        continue
    if isinstance(r, Exception):
        bad += 1
        if bad < 15: report.append(f"UTM fwd GL ok, Geodessa error: {lat!r} {lon!r} z{z} m{m}: {line} / {r}")
        continue
    zz, nn, x, y, gam, k = line.split()
    u = r.utm_ups
    if int(zz) != u.zone or (nn == "1") != u.northern:
        bad += 1
        report.append(f"UTM zone mismatch {lat!r} {lon!r} z{z}: GL {zz} {nn}, Geodessa {u.zone} {u.northern}")
        continue
    mxd = max(mxd, abs(u.easting - float(x)), abs(u.northing - float(y)))
report.append(f"UTM fwd: {len(pts)} cases, {bad} status mismatches, max pos diff {mxd:.3g} m")

# 4. UTM reverse: limits.
pts = []
for _ in range(4000):
    zone = rng.choice([0, rng.randint(1, 60)])
    n = rng.choice([0, 1])
    if zone:
        x = rng.choice([0, 1e6, 1e5, 9e5, rng.uniform(-1e5, 1.1e6)]) + rng.choice([0, 1e-3, -1e-3])
        y = rng.choice([-9.1e6, 9.6e6, 9e5, 1.96e7, -9e6, 9.5e6, 1e6, 1.95e7, 0, 1e7, rng.uniform(-1e7, 2e7)]) + rng.choice([0, 1e-3, -1e-3])
    else:
        x = rng.choice([1.2e6, 2.8e6, 7e5, 3.3e6, rng.uniform(6e5, 3.4e6)]) + rng.choice([0, 1e-3, -1e-3])
        y = rng.choice([1.2e6, 2.8e6, 7e5, 3.3e6, rng.uniform(6e5, 3.4e6)]) + rng.choice([0, 1e-3, -1e-3])
    pts.append((zone, n, x, y, rng.choice([0, 1])))
res = gl([f"utmr {z} {n} {x!r} {y!r} {m}" for z, n, x, y, m in pts])
bad = 0; mxd = 0.0
for (z, n, x, y, m), line in zip(pts, res):
    r = try_(lambda: g._unproject_utm_ups(g.UtmUpsPoint(z, n == 1, x, y), m == 1))
    if line.startswith("ERR") != isinstance(r, Exception):
        bad += 1
        if bad < 15: report.append(f"UTM rev status: {z} {n} {x!r} {y!r} m{m}: {line} / {r}")
        continue
    if not isinstance(r, Exception):
        la, lo, *_ = map(float, line.split())
        mxd = max(mxd, abs(r.point.lat - la), 0 if abs(la) > 89.99999 else abs(((r.point.lon - lo) + 180) % 360 - 180))
report.append(f"UTM rev: {len(pts)} cases, {bad} status mismatches, max deg diff {mxd:.3g}")

# 5. MGRS from lat/lon (toMgrs) at all precisions: GL as GeoConvert does it.
pts = []
for _ in range(6000):
    kind = rng.random()
    if kind < 0.5:
        lat, lon = rng.uniform(-90, 90), rng.uniform(-180, 180)
    else:
        lat = rng.choice([-80, -72, -8, 0, 8, 56, 64, 72, 84, 80, 70, 71, 79]) + rng.choice([0, 1e-9, -1e-9, 1e-13, -1e-13, 1e-6, -1e-6])
        lon = rng.uniform(-180, 180)
    pts.append((lat, lon, rng.randint(-1, 11)))
lines = []
for lat, lon, p in pts:
    lines.append(f"utm {lat!r} {lon!r} -1 0")
res = gl(lines)
lines2 = []
for (lat, lon, p), line in zip(pts, res):
    if line.startswith("ERR"):
        lines2.append("bogus")
    else:
        zz, nn, x, y, *_ = line.split()
        lines2.append(f"mgrs {zz} {nn} {x} {y} {lat!r} {p}")
res2 = gl(lines2)
bad = 0
for (lat, lon, p), line in zip(pts, res2):
    r = try_(lambda: g.to_mgrs(g.LatLon(lat, lon), p))
    s = r if not isinstance(r, Exception) else "ERR"
    if (line.startswith("ERR") and s == "ERR") or s == line:
        continue
    bad += 1
    if bad < 20: report.append(f"toMgrs {lat!r} {lon!r} p{p}: GL {line} Geodessa {s}")
report.append(f"toMgrs: {len(pts)} cases, {bad} mismatches")

# 6. utmUpsToMgrs from UTM/UPS coordinates (no latitude).
pts = []
for _ in range(8000):
    zone = rng.choice([0, rng.randint(1, 60), rng.randint(1, 60)])
    n = rng.choice([0, 1])
    if zone:
        x = rng.choice([1e5, 9e5, rng.uniform(5e4, 9.5e5), rng.randint(1, 9) * 1e5])
        y = rng.choice([-9e6, 9.5e6, 1e6, 1.95e7, 0.0, 1e7, rng.uniform(-9.1e6, 1.96e7), rng.randint(-90, 195) * 1e5, rng.uniform(-9.1e6, 1.96e7)])
    else:
        x = rng.choice([1.3e6, 2.7e6, 8e5, 3.2e6, 2e6, rng.uniform(7e5, 3.3e6)])
        y = rng.choice([1.3e6, 2.7e6, 8e5, 3.2e6, 2e6, rng.uniform(7e5, 3.3e6)])
    pts.append((zone, n, x, y, rng.randint(-1, 11)))
res = gl([f"mgrs {z} {n} {x!r} {y!r} none {p}" for z, n, x, y, p in pts])
bad = 0
for (z, n, x, y, p), line in zip(pts, res):
    r = try_(lambda: g.utm_ups_to_mgrs(g.UtmUpsPoint(z, n == 1, x, y), p))
    s = r if not isinstance(r, Exception) else f"ERR {r}"
    if (line.startswith("ERR") and s.startswith("ERR")) or s == line:
        continue
    bad += 1
    if bad < 25: report.append(f"utmUpsToMgrs {z} {n} {x!r} {y!r} p{p}: GL {line} | Geodessa {s}")
report.append(f"utmUpsToMgrs: {len(pts)} cases, {bad} mismatches")

# 7. parseMgrs: random strings from the letter sets.
L = "ABCDEFGHJKLMNPQRSTUVWXYZ"
strs = []
for _ in range(8000):
    zone = rng.choice(["", str(rng.randint(1, 60)), "%02d" % rng.randint(1, 9), "0", "61"])
    band = rng.choice(L + "IO")
    sq = "".join(rng.choice(L) for _ in range(rng.choice([0, 2, 2, 2, 1])))
    nd = rng.choice([0, 1, 2, 4, 6, 10, 22, 24, 3])
    digs = "".join(rng.choice("0123456789") for _ in range(nd))
    s = zone + band + sq + digs
    if rng.random() < 0.2: s = s.lower()
    strs.append((s, rng.choice([0, 1])))
res = gl([f"mgrsr {s} {c}" for s, c in strs])
bad = 0; mxd = 0.0
for (s, c), line in zip(strs, res):
    r = try_(lambda: g.parse_mgrs(s, c == 1))
    if line.startswith("ERR") != isinstance(r, Exception):
        bad += 1
        if bad < 20: report.append(f"parseMgrs {s} c{c}: GL {line} | Geodessa {r if isinstance(r, Exception) else (r.utm_ups, r.precision)}")
        continue
    if not isinstance(r, Exception):
        zz, nn, x, y, pr = line.split()
        u = r.utm_ups
        if (int(zz), nn == "1", int(pr)) != (u.zone, u.northern, r.precision) or float(x) != u.easting or float(y) != u.northing:
            bad += 1
            if bad < 20: report.append(f"parseMgrs value {s}: GL {line} | Geodessa {u} {r.precision}")
report.append(f"parseMgrs: {len(strs)} cases, {bad} mismatches")
print("\n".join(report))
