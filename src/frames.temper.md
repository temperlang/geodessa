# Reference frames

Points as geodetic latitude, longitude, and height above the
ellipsoid; as Earth-centered, Earth-fixed (ECEF) Cartesian
coordinates; and in a local tangent plane at an observer: east, north,
up (ENU), north, east, down (NED), or azimuth, elevation, and range
(AER). Angles are in degrees, lengths in meters, latitude always
first.

Points are objects everywhere in Geodessa, never loose numbers, so
latitude and longitude can't trade places: a function takes `LatLon`s
(or `GeodeticPoint`s, with a height), and results hold them, ready to
pass on.

    export @data class LatLon(public lat: Float64, public lon: Float64) {}

A box from its south-west corner to its north-east one, as map tiles
and geohash cells are, with `west` never past `east`.

    export class LatLonBounds(public southWest: LatLon, public northEast: LatLon) {
      public get south(): Float64 { southWest.lat }
      public get west(): Float64 { southWest.lon }
      public get north(): Float64 { northEast.lat }
      public get east(): Float64 { northEast.lon }
      public get center(): LatLon { new LatLon((south + north) / 2.0, (west + east) / 2.0) }
    }

    export class GeodeticPoint(
      public latitude: Float64,
      public longitude: Float64,
      public height: Float64,
    ) {}

    export class Ecef(public x: Float64, public y: Float64, public z: Float64) {}

    export class Enu(public east: Float64, public north: Float64, public up: Float64) {}

    export class Ned(public north: Float64, public east: Float64, public down: Float64) {}

Azimuth clockwise from north in [0, 360), elevation above the horizon
in [-90, 90], and the straight-line range.

    export class Aer(public azimuth: Float64, public elevation: Float64, public range: Float64) {}

## Geodetic to ECEF

The closed formula, with N the radius of curvature in the prime
vertical. The degrees go through `sincosd`, so points on the axes come
out exact.

    let geodeticToEcef(e: Ellipsoid, lat: Float64, lon: Float64, h: Float64): Ecef {
      let p = sincosd(latFix(lat));
      let l = sincosd(lon);
      let n = e.a / (1.0 - e.e2 * sq(p.s)).sqrt();
      let r = (n + h) * p.c;
      new Ecef(r * l.c, r * l.s, (n * (1.0 - e.e2) + h) * p.s)
    }

## ECEF to geodetic

In closed form, after Vermeille (*Journal of Geodesy* 85, 2011), as
Karney's GeographicLib `Geocentric` class does it: one quartic, solved
directly, valid for oblate and prolate ellipsoids, inside and outside
the body. The error is round-off: about 5 nm for points near the
Earth's surface, under 1e-15 of the distance from the center far out.
The center itself gives the pole, at height -b. Points so far out
that squares would overflow are scaled down first.

    let ecefToGeodetic(e: Ellipsoid, x: Float64, y: Float64, z: Float64): GeodeticPoint {
      let a = e.a;
      let f = e.f;
      let e2 = e.e2;
      let e2m = sq(1.0 - f);
      let e2a = e2.abs();
      let e4a = sq(e2);
      var r = hypot(x, y);
      let lon = atan2d(if (isZero(r)) { 0.0 } else { y }, if (isZero(r)) { 1.0 } else { x });
      var hh = hypot(r, z);
      var sphi = 0.0;
      var cphi = 0.0;
      var height = 0.0;
      if (hh > 2.0 * a / 2.220446049250313e-16) {
        // Far enough out to be a sphere.
        r = hypot(x / 2.0, y / 2.0);
        let big = hypot(z / 2.0, r);
        sphi = (z / 2.0) / big;
        cphi = r / big;
        height = hh - a;
      } else if (isZero(e4a)) {
        let zz = if (isZero(hh)) { 1.0 } else { z };
        let big = hypot(zz, r);
        sphi = zz / big;
        cphi = r / big;
        height = hh - a;
      } else {
        var p = sq(r / a);
        var q = e2m * sq(z / a);
        let rr = (p + q - e4a) / 6.0;
        if (f < 0.0) {
          let t = p;
          p = q;
          q = t;
        }
        if (!(isZero(e4a * q) && !(rr > 0.0))) {
          let s = e4a * p * q / 4.0;
          let r2 = sq(rr);
          let r3 = rr * r2;
          let disc = s * (2.0 * r3 + s);
          var u = rr;
          if (ge0(disc)) {
            var t3 = s + r3;
            t3 += if (lt0(t3)) { -disc.sqrt() } else { disc.sqrt() };
            let t = cbrt(t3);
            u += t + (if (isZero(t)) { 0.0 } else { r2 / t });
          } else {
            let ang = (-disc).sqrt().atan2(-(s + r3));
            u += 2.0 * rr * (ang / 3.0).cos();
          }
          let v = (sq(u) + e4a * q).sqrt();
          let uv = if (lt0(u)) { e4a * q / (v - u) } else { u + v };
          let w = (e2a * (uv - q) / (2.0 * v)).max(0.0);
          let k = uv / ((uv + sq(w)).sqrt() + w);
          let k1 = if (ge0(f)) { k } else { k - e2 };
          let k2 = if (ge0(f)) { k + e2 } else { k };
          let d = k1 * r / k2;
          let big = hypot(z / k1, r / k2);
          sphi = (z / k1) / big;
          cphi = (r / k2) / big;
          height = (1.0 - e2m / k1) * hypot(d, z);
        } else {
          // On the equatorial plane, inside the evolute.
          let zz = ((if (ge0(f)) { e4a - p } else { p }) / e2m).sqrt();
          let xx = (if (lt0(f)) { e4a - p } else { p }).sqrt();
          let big = hypot(zz, xx);
          sphi = zz / big;
          cphi = xx / big;
          if (signBit(z)) { sphi = -sphi; }
          height = -a * (if (ge0(f)) { e2m } else { 1.0 }) * big / e2a;
        }
      }
      new GeodeticPoint(atan2d(sphi, cphi), lon, height)
    }

## Local tangent planes

A frame at an observer's point: east, north, and up are along the
ellipsoid's surface normal there. Geodessa converts through ECEF, so
any two points work, however far apart (the frame is a plane, so far
points are below the horizon).

    export class LocalFrame {
      public ellipsoid: Ellipsoid;
      public origin: GeodeticPoint;
      private x0: Float64;
      private y0: Float64;
      private z0: Float64;
      // Sines and cosines of the origin's latitude and longitude.
      private sphi: Float64;
      private cphi: Float64;
      private slam: Float64;
      private clam: Float64;

      public constructor(ellipsoid: Ellipsoid, origin: GeodeticPoint) {
        this.ellipsoid = ellipsoid;
        this.origin = origin;
        let c = geodeticToEcef(ellipsoid, origin.latitude, origin.longitude, origin.height);
        this.x0 = c.x;
        this.y0 = c.y;
        this.z0 = c.z;
        let p = sincosd(origin.latitude);
        let l = sincosd(origin.longitude);
        this.sphi = p.s;
        this.cphi = p.c;
        this.slam = l.s;
        this.clam = l.c;
      }

      /** The ECEF point as east, north, and up from the origin. */
      public ecefToEnu(point: Ecef): Enu {
        let dx = point.x - x0;
        let dy = point.y - y0;
        let dz = point.z - z0;
        let t = clam * dx + slam * dy;
        new Enu(
          -slam * dx + clam * dy,
          -sphi * t + cphi * dz,
          cphi * t + sphi * dz,
        )
      }

      /** East, north, and up from the origin, as ECEF. */
      public enuToEcef(v: Enu): Ecef {
        let t = -sphi * v.north + cphi * v.up;
        new Ecef(
          x0 - slam * v.east + clam * t,
          y0 + clam * v.east + slam * t,
          z0 + cphi * v.north + sphi * v.up,
        )
      }

      public toEnu(point: GeodeticPoint): Enu {
        ecefToEnu(geodeticToEcef(ellipsoid, point.latitude, point.longitude, point.height))
      }

      public fromEnu(v: Enu): GeodeticPoint {
        let c = enuToEcef(v);
        ecefToGeodetic(ellipsoid, c.x, c.y, c.z)
      }

      public toNed(point: GeodeticPoint): Ned {
        let v = toEnu(point);
        new Ned(v.north, v.east, -v.up)
      }

      public fromNed(v: Ned): GeodeticPoint {
        fromEnu(new Enu(v.east, v.north, -v.down))
      }

      public toAer(point: GeodeticPoint): Aer { enuToAer(toEnu(point)) }

      public fromAer(v: Aer): GeodeticPoint { fromEnu(aerToEnu(v)) }
    }

ENU and AER from each other, in the same frame.

    export let enuToAer(v: Enu): Aer {
      let horizontal = hypot(v.east, v.north);
      var az = atan2d(v.east, v.north);
      if (az < 0.0) { az += 360.0; }
      if (az >= 360.0) { az -= 360.0; }
      new Aer(az + 0.0, atan2d(v.up, horizontal), hypot(horizontal, v.up))
    }

    export let aerToEnu(v: Aer): Enu {
      let a = sincosd(v.azimuth);
      let e = sincosd(v.elevation);
      let horizontal = v.range * e.c;
      new Enu(horizontal * a.s, horizontal * a.c, v.range * e.s)
    }

## Tests

    let close(a: Float64, b: Float64, tol: Float64): Boolean {
      (a - b).abs() <= tol
    }

    test("geodetic to ECEF on the axes") {
      let x = wgs84.toEcef(new GeodeticPoint(0.0, 0.0, 0.0));
      assert(x.x == 6378137.0 && x.y == 0.0 && x.z == 0.0);
      let y = wgs84.toEcef(new GeodeticPoint(0.0, 90.0, 10.0));
      assert(y.x == 0.0 && y.y == 6378147.0 && y.z == 0.0);
      let n = wgs84.toEcef(new GeodeticPoint(90.0, 0.0, 0.0));
      assert(n.x == 0.0 && close(n.z, wgs84.b, 1.0e-9));
      let s = wgs84.toEcef(new GeodeticPoint(-90.0, 0.0, -100.0));
      assert(close(s.z, -wgs84.b + 100.0, 1.0e-9));
      let p = wgs84.toEcef(new GeodeticPoint(45.0, 45.0, 1000.0));
      assert(close(p.x, 3194919.1450605746, 1.0e-8));
      assert(close(p.y, 3194919.1450605746, 1.0e-8));
      assert(close(p.z, 4488055.515647106, 1.0e-8));
    }

The reverse conversion, checked by the forward one, which is a closed
formula: every point of a grid of latitudes, longitudes, and heights
from 5 km below the surface to beyond geostationary orbit must come
back within 1e-12° (0.1 µm on the Earth) and 10 nm in height, or a
part in 10¹⁵ of its distance from the center far out.

    let roundTrips(e: Ellipsoid): Boolean {
      let heights = [-5000.0, 0.0, 8848.86, 4.0e5, 3.6e7];
      var ok = true;
      for (var i = -12; i <= 12; i += 1) {
        let lat = i.toFloat64() * 7.5;
        for (var j = -4; j <= 4; j += 1) {
          let lon = j.toFloat64() * 44.9;
          for (let h of heights) {
            let c = e.toEcef(new GeodeticPoint(lat, lon, h));
            let g = e.fromEcef(c);
            let r = hypot(hypot(c.x, c.y), c.z);
            let latOk = close(g.latitude, lat, 1.0e-12);
            let lonOk = lat.abs() == 90.0 || close(g.longitude, lon, 1.0e-12);
            let hOk = close(g.height, h, 1.0e-8.max(r * 1.0e-15));
            if (!(latOk && lonOk && hOk)) {
              console.log("round trip ${lat.toString()} ${lon.toString()} ${h.toString()}: ${g.latitude.toString()} ${g.longitude.toString()} ${g.height.toString()}");
              ok = false;
            }
          }
        }
      }
      ok
    }

    test("ECEF round trips on Earth, Mars, the Moon, and prolate") {
      assert(roundTrips(wgs84));
      assert(roundTrips(iauMars));
      assert(roundTrips(iauMoon));
      assert(roundTrips(iauJupiter));
      assert(roundTrips(Ellipsoid.fromFlattening(6.4e6, -1.0 / 150.0) orelse panic()));
    }

    test("ECEF to geodetic at the center and on the equatorial plane") {
      let c = wgs84.fromEcef(new Ecef(0.0, 0.0, 0.0));
      assert(c.latitude == 90.0 && close(c.height, -wgs84.b, 1.0e-6));
      // Deep inside, near the center, the answer is one of several
      // nearest surface points, but it must give back the same point.
      for (let p of [[1000.0, 0.0, 0.0], [0.0, 2000.0, -10.0], [30000.0, 100.0, 5.0]]) {
        let g = wgs84.fromEcef(new Ecef(p[0], p[1], p[2]));
        let b = wgs84.toEcef(g);
        assert(close(b.x, p[0], 1.0e-6) && close(b.y, p[1], 1.0e-6) && close(b.z, p[2], 1.0e-6));
      }
      let g = wgs84.fromEcef(new Ecef(6378137.0, 0.0, 0.0));
      assert(g.latitude == 0.0 && g.longitude == 0.0 && close(g.height, 0.0, 1.0e-9));
    }

    test("ENU, NED, and AER") {
      let frame = wgs84.localFrame(new GeodeticPoint(45.0, 7.0, 300.0));
      // Straight up.
      let up = frame.toEnu(new GeodeticPoint(45.0, 7.0, 1300.0));
      assert(close(up.east, 0.0, 1.0e-8) && close(up.north, 0.0, 1.0e-8) && close(up.up, 1000.0, 1.0e-8));
      let aer = frame.toAer(new GeodeticPoint(45.0, 7.0, 1300.0));
      assert(close(aer.elevation, 90.0, 1.0e-9) && close(aer.range, 1000.0, 1.0e-8));
      // A point to the north is at azimuth 0, below the horizon.
      let north = frame.toAer(new GeodeticPoint(45.01, 7.0, 300.0));
      assert(angDiff(north.azimuth, 0.0).s.abs() < 1.0e-9 && north.elevation < 0.0);
      let east = frame.toAer(new GeodeticPoint(45.0, 7.01, 300.0));
      assert(close(east.azimuth, 90.0, 0.01));
      let west = frame.toAer(new GeodeticPoint(45.0, 6.99, 300.0));
      assert(close(west.azimuth, 270.0, 0.01));
      // NED is ENU's axes swapped, with down for up.
      let ned = frame.toNed(new GeodeticPoint(45.1, 7.2, 900.0));
      let enu = frame.toEnu(new GeodeticPoint(45.1, 7.2, 900.0));
      assert(ned.north == enu.north && ned.east == enu.east && ned.down == -enu.up);
      // And back.
      let g = frame.fromEnu(enu);
      assert(close(g.latitude, 45.1, 1.0e-12) && close(g.longitude, 7.2, 1.0e-12) && close(g.height, 900.0, 1.0e-8));
      let g2 = frame.fromNed(ned);
      assert(close(g2.latitude, 45.1, 1.0e-12) && close(g2.height, 900.0, 1.0e-8));
      let a = frame.toAer(new GeodeticPoint(45.1, 7.2, 900.0));
      let g3 = frame.fromAer(a);
      assert(close(g3.latitude, 45.1, 1.0e-12) && close(g3.longitude, 7.2, 1.0e-12) && close(g3.height, 900.0, 1.0e-8));
    }

    test("bounds: corners, edges, and center") {
      let b = new LatLonBounds(new LatLon(10.0, -20.0), new LatLon(30.0, 40.0));
      assert(b.south == 10.0 && b.west == -20.0 && b.north == 30.0 && b.east == 40.0);
      assert(b.center.lat == 20.0 && b.center.lon == 10.0);
    }

    test("a local frame at the pole") {
      let frame = wgs84.localFrame(new GeodeticPoint(90.0, 0.0, 0.0));
      // From the north pole, every direction is south; longitude 0 lies
      // at azimuth 180 in the frame of longitude 0.
      let a = frame.toAer(new GeodeticPoint(89.0, 0.0, 0.0));
      assert(close(a.azimuth, 180.0, 1.0e-9));
      let b = frame.toAer(new GeodeticPoint(89.0, 90.0, 0.0));
      assert(close(b.azimuth, 90.0, 1.0e-9));
    }
