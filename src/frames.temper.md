# Reference frames

Points as geodetic latitude, longitude, and height above the
ellipsoid; as Earth-centered, Earth-fixed (ECEF) Cartesian
coordinates; and in a local tangent plane at an observer: east, north,
up (ENU), north, east, down (NED), or azimuth, elevation, and range
(AER). Angles are in degrees, lengths in meters, latitude always
first.

    export class LatLon(public latitude: Float64, public longitude: Float64) {}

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

      public constructor(ellipsoid: Ellipsoid, latitude: Float64, longitude: Float64, height: Float64) {
        this.ellipsoid = ellipsoid;
        this.origin = new GeodeticPoint(latitude, longitude, height);
        let c = geodeticToEcef(ellipsoid, latitude, longitude, height);
        this.x0 = c.x;
        this.y0 = c.y;
        this.z0 = c.z;
        let p = sincosd(latitude);
        let l = sincosd(longitude);
        this.sphi = p.s;
        this.cphi = p.c;
        this.slam = l.s;
        this.clam = l.c;
      }

      /** The ECEF point as east, north, and up from the origin. */
      public ecefToEnu(x: Float64, y: Float64, z: Float64): Enu {
        let dx = x - x0;
        let dy = y - y0;
        let dz = z - z0;
        let t = clam * dx + slam * dy;
        new Enu(
          -slam * dx + clam * dy,
          -sphi * t + cphi * dz,
          cphi * t + sphi * dz,
        )
      }

      /** East, north, and up from the origin, as ECEF. */
      public enuToEcef(east: Float64, north: Float64, up: Float64): Ecef {
        let t = -sphi * north + cphi * up;
        new Ecef(
          x0 - slam * east + clam * t,
          y0 + clam * east + slam * t,
          z0 + cphi * north + sphi * up,
        )
      }

      public toEnu(latitude: Float64, longitude: Float64, height: Float64): Enu {
        let c = geodeticToEcef(ellipsoid, latitude, longitude, height);
        ecefToEnu(c.x, c.y, c.z)
      }

      public fromEnu(east: Float64, north: Float64, up: Float64): GeodeticPoint {
        let c = enuToEcef(east, north, up);
        ecefToGeodetic(ellipsoid, c.x, c.y, c.z)
      }

      public toNed(latitude: Float64, longitude: Float64, height: Float64): Ned {
        let v = toEnu(latitude, longitude, height);
        new Ned(v.north, v.east, -v.up)
      }

      public fromNed(north: Float64, east: Float64, down: Float64): GeodeticPoint {
        fromEnu(east, north, -down)
      }

      public toAer(latitude: Float64, longitude: Float64, height: Float64): Aer {
        enuToAer(toEnu(latitude, longitude, height))
      }

      public fromAer(azimuth: Float64, elevation: Float64, range: Float64): GeodeticPoint {
        let v = aerToEnu(azimuth, elevation, range);
        fromEnu(v.east, v.north, v.up)
      }
    }

ENU and AER from each other, in the same frame.

    export let enuToAer(v: Enu): Aer {
      let horizontal = hypot(v.east, v.north);
      var az = atan2d(v.east, v.north);
      if (az < 0.0) { az += 360.0; }
      if (az >= 360.0) { az -= 360.0; }
      new Aer(az + 0.0, atan2d(v.up, horizontal), hypot(horizontal, v.up))
    }

    export let aerToEnu(azimuth: Float64, elevation: Float64, range: Float64): Enu {
      let a = sincosd(azimuth);
      let e = sincosd(elevation);
      let horizontal = range * e.c;
      new Enu(horizontal * a.s, horizontal * a.c, range * e.s)
    }
