# Sphere formulas

The classic great-circle formulas on a sphere: distance (haversine
and a better-conditioned form),
bearings, destination, midpoint, and cross-track and along-track
distances. They're fast and simple, and good enough for many uses,
but the Earth isn't a sphere: on it, with the mean radius, haversine
distances are off from the true geodesic by up to about 0.5%, tens of
kilometers on long paths, so use [geodesics](geodesic.temper.md) when
it matters. Angles are in degrees, lengths in the radius's units.

    export class Sphere(public radius: Float64) {

The great-circle distance between two points, from the `atan2` of the
cross and dot products of their unit vectors (Vincenty's formula for
the sphere), which is accurate at every distance, antipodes included.

      public distance(point1: LatLon, point2: LatLon): Float64 {
        radius * centralAngle(point1.lat, point1.lon, point2.lat, point2.lon)
      }

The same by the haversine formula, the one most code uses: as good for
short and medium distances, but near antipodes it loses about half its
digits (centimeters to a meter on the Earth), as an arcsine near 1
must.

      public haversineDistance(point1: LatLon, point2: LatLon): Float64 {
        let dlat = toRadians(point2.lat - point1.lat);
        let dlon = toRadians(angDiff(point1.lon, point2.lon).s);
        let p1 = sincosd(point1.lat);
        let p2 = sincosd(point2.lat);
        let h = sq((dlat / 2.0).sin()) + p1.c * p2.c * sq((dlon / 2.0).sin());
        radius * 2.0 * h.min(1.0).sqrt().asin()
      }

The initial bearing at the first point, clockwise from north in [0,
360), and the final bearing on arrival at the second.

      public initialBearing(point1: LatLon, point2: LatLon): Float64 {
        let p1 = sincosd(point1.lat);
        let p2 = sincosd(point2.lat);
        let d = sincosd(angDiff(point1.lon, point2.lon).s);
        let y = d.s * p2.c;
        let x = p1.c * p2.s - p1.s * p2.c * d.c;
        to360(atan2d(y, x))
      }

      public finalBearing(point1: LatLon, point2: LatLon): Float64 {
        to360(initialBearing(point2, point1) + 180.0)
      }

The point reached from a start, heading `bearing`, after `distance`.

      public destination(start: LatLon, bearing: Float64, distance: Float64): LatLon {
        let d = distance / radius;
        let sd = d.sin();
        let cd = d.cos();
        let p = sincosd(start.lat);
        let b = sincosd(bearing);
        let s2 = (p.s * cd + p.c * sd * b.c).max(-1.0).min(1.0);
        let lat2 = toDegrees(s2.asin());
        let dlon = atan2d(b.s * sd * p.c, cd - p.s * s2);
        new LatLon(lat2, angNormalize(start.lon + dlon))
      }

The point halfway along the great circle between two points.

      public midpoint(point1: LatLon, point2: LatLon): LatLon {
        let p1 = sincosd(point1.lat);
        let p2 = sincosd(point2.lat);
        let d = sincosd(angDiff(point1.lon, point2.lon).s);
        let bx = p2.c * d.c;
        let by = p2.c * d.s;
        let lat = atan2d(p1.s + p2.s, hypot(p1.c + bx, by));
        let dlon = atan2d(by, p1.c + bx);
        new LatLon(lat, angNormalize(point1.lon + dlon))
      }

How far `point` is from the great circle through a path's `start` and
`end`: negative to the left of the path, positive to the right.

      public crossTrackDistance(start: LatLon, end: LatLon, point: LatLon): Float64 {
        radius * crossAngle(start, end, point)
      }

How far along the path, from its start, the point nearest `point` on
the path's great circle is.

      public alongTrackDistance(start: LatLon, end: LatLon, point: LatLon): Float64 {
        let d13 = centralAngle(start.lat, start.lon, point.lat, point.lon);
        let xt = crossAngle(start, end, point);
        let c = (d13.cos() / xt.cos()).max(-1.0).min(1.0);
        let along = c.acos();
        let b = toRadians(initialBearing(start, end) - initialBearing(start, point));
        if (b.cos() < 0.0) { -along * radius } else { along * radius }
      }

      private crossAngle(start: LatLon, end: LatLon, point: LatLon): Float64 {
        let d13 = centralAngle(start.lat, start.lon, point.lat, point.lon);
        let b13 = toRadians(initialBearing(start, point));
        let b12 = toRadians(initialBearing(start, end));
        (d13.sin() * (b13 - b12).sin()).max(-1.0).min(1.0).asin()
      }
    }

The Earth as a sphere of its mean radius, 6371008.8 m (IUGG's R1 for
GRS80, rounded to the decimeter as usually quoted).

    export let sphereEarth = new Sphere(6371008.8);

The central angle between two points, in radians.

    let centralAngle(lat1: Float64, lon1: Float64, lat2: Float64, lon2: Float64): Float64 {
      let p1 = sincosd(lat1);
      let p2 = sincosd(lat2);
      let d = sincosd(angDiff(lon1, lon2).s);
      let y = hypot(p2.c * d.s, p1.c * p2.s - p1.s * p2.c * d.c);
      let x = p1.s * p2.s + p1.c * p2.c * d.c;
      y.atan2(x)
    }

    let to360(x: Float64): Float64 {
      var y = remainder360(x);
      if (y < 0.0) { y += 360.0; }
      if (y >= 360.0) { y -= 360.0; }
      y + 0.0
    }

## Tests

    let close(a: Float64, b: Float64, tol: Float64): Boolean {
      (a - b).abs() <= tol
    }

    let r = 6371008.8;
    let earth = new Sphere(r);
    let quarter = r * Float64.pi / 2.0;

    test("haversine distances") {
      assert(close(earth.distance(new LatLon(0.0, 0.0), new LatLon(0.0, 90.0)), quarter, 1.0e-6));
      assert(close(earth.distance(new LatLon(0.0, 0.0), new LatLon(90.0, 0.0)), quarter, 1.0e-6));
      assert(close(earth.distance(new LatLon(0.0, 0.0), new LatLon(0.0, 180.0)), 2.0 * quarter, 1.0e-6));
      assert(close(earth.distance(new LatLon(10.0, 179.5), new LatLon(10.0, -179.5)), earth.distance(new LatLon(10.0, 0.0), new LatLon(10.0, 1.0)), 1.0e-6));
      assert(earth.distance(new LatLon(12.0, 34.0), new LatLon(12.0, 34.0)) == 0.0);
      // Nearly antipodal, `distance` stays accurate, while the
      // haversine formula's arcsine loses about half its digits.
      let nearly = 2.0 * quarter * (179.9999 / 180.0);
      assert(close(earth.distance(new LatLon(0.0, 0.0), new LatLon(0.0, 179.9999)), nearly, 1.0e-6));
      assert(close(earth.haversineDistance(new LatLon(0.0, 0.0), new LatLon(0.0, 179.9999)), nearly, 1.0));
      assert(close(earth.haversineDistance(new LatLon(0.0, 0.0), new LatLon(0.0, 90.0)), quarter, 1.0e-6));
      assert(close(earth.haversineDistance(new LatLon(51.5, -0.12), new LatLon(40.7, -74.0)), earth.distance(new LatLon(51.5, -0.12), new LatLon(40.7, -74.0)), 1.0e-6));
      assert(sphereEarth.radius == 6371008.8);
    }

    test("bearings") {
      assert(close(earth.initialBearing(new LatLon(0.0, 0.0), new LatLon(0.0, 90.0)), 90.0, 1.0e-12));
      assert(close(earth.initialBearing(new LatLon(0.0, 0.0), new LatLon(10.0, 0.0)), 0.0, 1.0e-12));
      assert(close(earth.initialBearing(new LatLon(0.0, 0.0), new LatLon(-10.0, 0.0)), 180.0, 1.0e-12));
      assert(close(earth.initialBearing(new LatLon(0.0, 10.0), new LatLon(0.0, 0.0)), 270.0, 1.0e-12));
      // Along a great circle from 45°N heading east, the bearing turns.
      let b1 = earth.initialBearing(new LatLon(45.0, 0.0), new LatLon(45.0, 90.0));
      let b2 = earth.finalBearing(new LatLon(45.0, 0.0), new LatLon(45.0, 90.0));
      assert(b1 < 90.0 && b2 > 90.0 && close(b1 + b2, 180.0, 1.0e-12));
    }

    test("destination and midpoint") {
      let d = earth.destination(new LatLon(0.0, 0.0), 90.0, quarter);
      assert(close(d.lat, 0.0, 1.0e-12) && close(d.lon, 90.0, 1.0e-12));
      let n = earth.destination(new LatLon(0.0, 20.0), 0.0, quarter);
      assert(close(n.lat, 90.0, 1.0e-9));
      let w = earth.destination(new LatLon(0.0, 170.0), 90.0, quarter);
      assert(close(w.lon, -100.0, 1.0e-9));
      let m = earth.midpoint(new LatLon(0.0, 0.0), new LatLon(0.0, 90.0));
      assert(close(m.lat, 0.0, 1.0e-12) && close(m.lon, 45.0, 1.0e-12));
      let p = earth.midpoint(new LatLon(10.0, 179.0), new LatLon(10.0, -179.0));
      assert(close(p.lon.abs(), 180.0, 1.0e-9));
      // A destination's distance is what was asked.
      let q = earth.destination(new LatLon(51.5, -0.12), 123.0, 4.0e6);
      assert(close(earth.distance(new LatLon(51.5, -0.12), q), 4.0e6, 1.0e-6));
    }

    test("cross-track and along-track distances") {
      // The path runs east along the equator; 10°N is to its left.
      let x = earth.crossTrackDistance(new LatLon(0.0, 0.0), new LatLon(0.0, 90.0), new LatLon(10.0, 45.0));
      assert(close(x, -r * Float64.pi / 18.0, 1.0e-6));
      let y = earth.crossTrackDistance(new LatLon(0.0, 0.0), new LatLon(0.0, 90.0), new LatLon(-10.0, 45.0));
      assert(close(y, r * Float64.pi / 18.0, 1.0e-6));
      let a = earth.alongTrackDistance(new LatLon(0.0, 0.0), new LatLon(0.0, 90.0), new LatLon(10.0, 45.0));
      assert(close(a, r * Float64.pi / 4.0, 1.0e-6));
    }
