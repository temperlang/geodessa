# Ellipsoids

An ellipsoid of revolution, by its equatorial radius `a` and its
flattening `f = (a - b) / a`, where `b` is the polar radius. Oblate
bodies, like the Earth, have `f > 0`; prolate ones, longer pole to
pole, have `f < 0`; and a sphere has `f = 0`. Lengths are in meters.

Geodessa's errors share one root, `GeodessaError`.

    export sealed interface GeodessaError extends Error {}

An ellipsoid that can't be: a radius that isn't finite and positive.

    export class InvalidEllipsoid(public message: String) extends GeodessaError {
      public toString(): String { message }
    }

    export class Ellipsoid {
      /** The equatorial radius, in meters. */
      public a: Float64;
      /** The flattening, (a - b) / a: negative when prolate. */
      public f: Float64;
      /** The polar radius, in meters. */
      public b: Float64;
      /** The eccentricity squared, f (2 - f): negative when prolate. */
      public e2: Float64;
      /** The second eccentricity squared, e2 / (1 - e2). */
      public ep2: Float64;
      /** The third flattening, f / (2 - f). */
      public n: Float64;
      /** The mean radius, (2a + b) / 3 (IUGG's R1). */
      public meanRadius: Float64;

      private constructor(a: Float64, f: Float64, b: Float64): Void throws GeodessaError {
        if (!(isFinite(a) && a > 0.0)) {
          throw new InvalidEllipsoid("equatorial radius must be finite and positive");
        }
        if (!(isFinite(b) && b > 0.0)) {
          throw new InvalidEllipsoid("polar radius must be finite and positive");
        }
        this.a = a;
        this.f = f;
        this.b = b;
        this.e2 = f * (2.0 - f);
        this.ep2 = this.e2 / sq(1.0 - f);
        this.n = f / (2.0 - f);
        this.meanRadius = (2.0 * a + b) / 3.0;
      }

      /** A geodetic point (latitude and longitude in degrees, height in meters) to ECEF. */
      public toEcef(point: GeodeticPoint): Ecef {
        geodeticToEcef(this, point.lat, point.lon, point.height)
      }

      /** An ECEF point to geodetic latitude, longitude, and height. */
      public fromEcef(point: Ecef): GeodeticPoint {
        ecefToGeodetic(this, point.x, point.y, point.z)
      }

      /** The local tangent plane (ENU, NED, AER) at a point. */
      public localFrame(origin: GeodeticPoint): LocalFrame {
        new LocalFrame(this, origin)
      }

      /** Geodesics on this ellipsoid. */
      public geodesic(): Geodesic { new Geodesic(this) }

      /** Rhumb lines on this ellipsoid. */
      public rhumb(): Rhumb { new Rhumb(this) }

      /** The transverse Mercator projection, `scaleFactor` (k0) on its central meridian. */
      public transverseMercator(scaleFactor: Float64): TransverseMercator throws GeodessaError {
        try new TransverseMercator(this, scaleFactor)
      }

      /** The polar stereographic projection, `scaleFactor` (k0) at the pole. */
      public polarStereographic(scaleFactor: Float64): PolarStereographic throws GeodessaError {
        try new PolarStereographic(this, scaleFactor)
      }

      /** The ellipsoid with equatorial radius `a` and flattening `f`. */
      public static fromFlattening(a: Float64, f: Float64): Ellipsoid throws GeodessaError {
        try new Ellipsoid(a, f, a * (1.0 - f))
      }

      /** The ellipsoid with equatorial radius `a` and polar radius `b`. */
      public static fromAxes(a: Float64, b: Float64): Ellipsoid throws GeodessaError {
        let f = if (a > 0.0) { (a - b) / a } else { 0.0 };
        try new Ellipsoid(a, f, b)
      }

      /** The sphere of the given radius. */
      public static sphere(radius: Float64): Ellipsoid throws GeodessaError {
        try new Ellipsoid(radius, 0.0, radius)
      }
    }

## Known ellipsoids

The Earth's two standard ellipsoids, by their defining constants:
WGS84 (NGA.STND.0036, as GPS uses) and GRS80 (Moritz, *Geodetic
Reference System 1980*, whose `1/f` is derived from its defining
constants, as the IUGG adopted it).

    export let wgs84: Ellipsoid = Ellipsoid.fromFlattening(6378137.0, 1.0 / 298.257223563) orelse panic();
    export let grs80: Ellipsoid = Ellipsoid.fromFlattening(6378137.0, 1.0 / 298.257222100882711243) orelse panic();

Other bodies, from the IAU Working Group on Cartographic Coordinates
and Rotational Elements' 2015 report (Archinal et al., *Celestial
Mechanics and Dynamical Astronomy* 130:22, 2018), equatorial and polar
radii as its tables give them in kilometers, here in meters. Bodies the
report gives as spheres are spheres here. These are reference shapes
for maps and coordinates, not geoids.

    let body(a: Float64, b: Float64): Ellipsoid {
      Ellipsoid.fromAxes(a, b) orelse panic()
    }

    export let iauSun: Ellipsoid = body(695700000.0, 695700000.0);
    export let iauMercury: Ellipsoid = body(2440530.0, 2438260.0);
    export let iauVenus: Ellipsoid = body(6051800.0, 6051800.0);
    export let iauEarth: Ellipsoid = body(6378136.6, 6356751.9);
    export let iauMoon: Ellipsoid = body(1737400.0, 1737400.0);
    export let iauMars: Ellipsoid = body(3396190.0, 3376200.0);
    export let iauJupiter: Ellipsoid = body(71492000.0, 66854000.0);
    export let iauSaturn: Ellipsoid = body(60268000.0, 54364000.0);
    export let iauUranus: Ellipsoid = body(25559000.0, 24973000.0);
    export let iauNeptune: Ellipsoid = body(24764000.0, 24341000.0);
    export let iauPluto: Ellipsoid = body(1188300.0, 1188300.0);

## Tests

    let close(a: Float64, b: Float64, tol: Float64): Boolean {
      (a - b).abs() <= tol
    }

    test("WGS84 and GRS80") {
      assert(wgs84.a == 6378137.0);
      assert(wgs84.f == 1.0 / 298.257223563);
      // b and e² as NGA's WGS84 standard gives them.
      assert(close(wgs84.b, 6356752.314245179, 1.0e-8));
      assert(close(wgs84.e2, 0.00669437999014132, 1.0e-17));
      assert(close(wgs84.meanRadius, 6371008.771415059, 1.0e-8));
      assert(grs80.a == 6378137.0);
      assert(close(grs80.b, 6356752.314140348, 1.0e-8));
      assert(grs80.f == 1.0 / 298.257222100882711243);
    }

    test("ellipsoids by axes, flattening, or radius") {
      let e = Ellipsoid.fromAxes(3396190.0, 3376200.0) orelse panic();
      assert(close(e.f, (3396190.0 - 3376200.0) / 3396190.0, 1.0e-18));
      assert(e.b == 3376200.0);
      let s = Ellipsoid.sphere(1737400.0) orelse panic();
      assert(s.f == 0.0 && s.b == 1737400.0 && s.e2 == 0.0);
      // Prolate: b > a, so f < 0 and e² < 0.
      let p = Ellipsoid.fromFlattening(6.4e6, -1.0 / 150.0) orelse panic();
      assert(p.b > p.a && p.e2 < 0.0);
      assert(close(p.n, (-1.0 / 150.0) / (2.0 + 1.0 / 150.0), 1.0e-18));
    }

    let flatError(a: Float64, f: Float64): String {
      do { Ellipsoid.fromFlattening(a, f); "ok" } catch (e) { e.message }
    }

    let axesError(a: Float64, b: Float64): String {
      do { Ellipsoid.fromAxes(a, b); "ok" } catch (e) { e.message }
    }

    test("bad ellipsoids throw") {
      assert(flatError(0.0, 0.0) == "equatorial radius must be finite and positive");
      assert(flatError(-1.0, 0.0) == "equatorial radius must be finite and positive");
      assert(flatError(1.0, 1.0) == "polar radius must be finite and positive");
      assert(flatError(1.0, NaN) == "polar radius must be finite and positive");
      assert(axesError(1.0, 0.0) == "polar radius must be finite and positive");
      assert(flatError(Infinity, 0.0) == "equatorial radius must be finite and positive");
    }

    test("bodies from the IAU's WGCCRE report") {
      assert(iauMoon.a == 1737400.0 && iauMoon.f == 0.0);
      assert(iauMars.a == 3396190.0 && iauMars.b == 3376200.0);
      assert(iauMercury.a == 2440530.0 && iauMercury.b == 2438260.0);
      assert(iauVenus.f == 0.0);
      assert(iauJupiter.a == 71492000.0 && iauJupiter.b == 66854000.0);
      assert(iauSaturn.b == 54364000.0);
      assert(iauUranus.a == 25559000.0);
      assert(iauNeptune.b == 24341000.0);
      assert(iauPluto.a == 1188300.0);
      assert(iauSun.a == 695700000.0);
      assert(close(iauEarth.a, 6378136.6, 1.0e-9));
    }
