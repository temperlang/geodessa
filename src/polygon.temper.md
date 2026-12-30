# Polygons

The perimeter and area of a polygon whose edges are geodesics, ported
from GeographicLib's `PolygonArea` (Charles Karney, MIT; see NOTICE).
Any size works, polygons around a pole and across the antimeridian
included, since the area sums the area under each edge (between the
geodesic and the equator) and counts the edges' crossings of the prime
meridian. Self-intersecting polygons add their loops algebraically, so
a figure eight's loops partly cancel.

Build a polygon point by point (`addPoint`) or edge by edge, by
azimuth and length (`addEdge`), and ask for the result at any time
(`compute`), or for the result with one more point or edge without
adding it (`testPoint`, `testEdge`). A polyline sums only lengths.

## Results

The number of points, the perimeter in meters (for a polygon, the
closing edge back to the first point included), and the area in square
meters (NaN for a polyline).

    export @data class PolygonResult(
      public count: Int,
      public perimeter: Float64,
      public area: Float64,
    ) {}

## Accumulating sums

A running sum held as two Float64s, `s + t`, about twice as precise as
one (Shewchuk's method, as GeographicLib's `Accumulator`), so a long
polygon's areas, some huge and cancelling, sum without losing digits.

    class Accumulator {
      public var s: Float64 = 0.0;
      public var t: Float64 = 0.0;

      public constructor(s: Float64, t: Float64) {
        this.s = s;
        this.t = t;
      }

      public copy(): Accumulator { new Accumulator(s, t) }

      public add(y: Float64): Void {
        let a = twoSum(y, t);
        let b = twoSum(a.s, s);
        s = b.s;
        t = b.c;
        if (isZero(s)) { s = a.c; } else { t += a.c; }
      }

      public sum(y: Float64): Float64 {
        if (isZero(y)) { return s; }
        let b = copy();
        b.add(y);
        b.s
      }

      public negate(): Void {
        s = -s;
        t = -t;
      }

      public reduce(y: Float64): Void {
        s = remainder(s, y);
        add(0.0);
      }
    }

## Crossing the prime meridian

How many times an edge from `lon1` to `lon2` crosses the prime
meridian eastward (+1) or westward (-1), which decides whether a
polygon goes around a pole.

    let transit(lon1In: Float64, lon2In: Float64): Int {
      let lon12 = angDiff(lon1In, lon2In).s;
      let lon1 = angNormalize(lon1In);
      let lon2 = angNormalize(lon2In);
      if (lon12 > 0.0 && ((lt0(lon1) && ge0(lon2)) || (lon1 > 0.0 && isZero(lon2)))) {
        1
      } else if (lt0(lon12) && lt0(lon2) && ge0(lon1)) {
        -1
      } else {
        0
      }
    }

The same for an edge added by azimuth and length, from its unrolled
longitudes.

    let transitDirect(lon1In: Float64, lon2In: Float64): Int {
      let lon1 = remainder(lon1In, 720.0);
      let lon2 = remainder(lon2In, 720.0);
      let in2 = if (ge0(lon2) && lon2 < 360.0) { 0 } else { 1 };
      let in1 = if (ge0(lon1) && lon1 < 360.0) { 0 } else { 1 };
      in2 - in1
    }

The sum of the areas under the edges, reduced to the polygon's area:
counterclockwise positive (or clockwise, with `reverse`), and with
`sign` a polygon traversed the other way gets a negative area, while
without it, it gets the area of the rest of the ellipsoid.

    let reduceArea(area0: Float64, sum: Float64, crossings: Int, reverse: Boolean, sign: Boolean): Float64 {
      var area = remainder(sum, area0);
      if ((crossings & 1) != 0) {
        area += (if (lt0(area)) { 1.0 } else { -1.0 }) * area0 / 2.0;
      }
      if (!reverse) { area = -area; }
      if (sign) {
        if (area > area0 / 2.0) {
          area -= area0;
        } else if (area <= -area0 / 2.0) {
          area += area0;
        }
      } else {
        if (area >= area0) {
          area -= area0;
        } else if (lt0(area)) {
          area += area0;
        }
      }
      0.0 + area
    }

## The polygon

    // The first and last points, before there are any.
    let nowhere = new LatLon(NaN, NaN);

    export class PolygonArea {
      public geodesic: Geodesic;
      public polyline: Boolean;
      /** The ellipsoid's whole area, in square meters. */
      public area0: Float64;
      private var num: Int = 0;
      private var crossings: Int = 0;
      private var areaSum: Accumulator;
      private var perimeterSum: Accumulator;
      private var first: LatLon = nowhere;
      private var last: LatLon = nowhere;
      // Geodesics with only what the edges need: lengths, and areas
      // for polygons.
      private edges: Geodesic;

      public constructor(geodesic: Geodesic, polyline: Boolean) {
        this.geodesic = geodesic;
        this.polyline = polyline;
        this.edges = geodesic.withOutputs({ class: GeodesicOutputs, distance: true, area: !polyline });
        this.area0 = 4.0 * Float64.pi * geodesic.c2value;
        this.areaSum = new Accumulator(0.0, 0.0);
        this.perimeterSum = new Accumulator(0.0, 0.0);
      }

      /** The number of points so far. */
      public get count(): Int { num }

      /** Back to no points. */
      public clear(): Void {
        num = 0;
        crossings = 0;
        areaSum = new Accumulator(0.0, 0.0);
        perimeterSum = new Accumulator(0.0, 0.0);
        first = nowhere;
        last = nowhere;
      }

The next point, joined to the last by a geodesic.

      public addPoint(point: LatLon): Void {
        if (num == 0) {
          first = point;
        } else {
          let r = edges.inverse(last, point);
          perimeterSum.add(r.s12);
          if (!polyline) {
            areaSum.add(r.area12);
            crossings += transit(last.lon, point.lon);
          }
        }
        last = point;
        num += 1;
      }

The next point, `s` meters from the last at azimuth `azi`. Does
nothing before the first point.

      public addEdge(azi: Float64, s: Float64): Void {
        if (num == 0) { return; }
        let r = edges.line(last, azi).unrolledPosition(s);
        perimeterSum.add(s);
        if (!polyline) {
          areaSum.add(r.area12);
          crossings += transitDirect(last.lon, r.point2.lon);
        }
        last = r.point2;
        num += 1;
      }

The perimeter and area so far. More points may be added after.

      public compute(reverse: Boolean = false, sign: Boolean = true): PolygonResult {
        if (num < 2) {
          return new PolygonResult(num, 0.0, if (polyline) { NaN } else { 0.0 });
        }
        if (polyline) {
          return new PolygonResult(num, perimeterSum.sum(0.0), NaN);
        }
        let r = edges.inverse(last, first);
        let total = areaSum.copy();
        total.add(r.area12);
        let c = crossings + transit(last.lon, first.lon);
        total.reduce(area0);
        new PolygonResult(num, perimeterSum.sum(r.s12), reduceArea(area0, total.sum(0.0), c, reverse, sign))
      }

The result with one more point, without adding it.

      public testPoint(point: LatLon, reverse: Boolean = false, sign: Boolean = true): PolygonResult {
        if (num == 0) {
          return new PolygonResult(1, 0.0, if (polyline) { NaN } else { 0.0 });
        }
        var perimeter = perimeterSum.sum(0.0);
        let there = edges.inverse(last, point);
        perimeter += there.s12;
        if (polyline) {
          return new PolygonResult(num + 1, perimeter, NaN);
        }
        let back = edges.inverse(point, first);
        perimeter += back.s12;
        let sum = areaSum.sum(0.0) + there.area12 + back.area12;
        let c = crossings + transit(last.lon, point.lon) + transit(point.lon, first.lon);
        new PolygonResult(num + 1, perimeter, reduceArea(area0, sum, c, reverse, sign))
      }

The result with one more edge, without adding it; NaN before the first
point.

      public testEdge(azi: Float64, s: Float64, reverse: Boolean = false, sign: Boolean = true): PolygonResult {
        if (num == 0) {
          return new PolygonResult(0, NaN, NaN);
        }
        var perimeter = perimeterSum.sum(0.0) + s;
        if (polyline) {
          return new PolygonResult(num + 1, perimeter, NaN);
        }
        let edge = edges.line(last, azi).unrolledPosition(s);
        let back = edges.inverse(edge.point2, first);
        perimeter += back.s12;
        let sum = areaSum.sum(0.0) + edge.area12 + back.area12;
        let c = crossings + transitDirect(last.lon, edge.point2.lon) + transit(edge.point2.lon, first.lon);
        new PolygonResult(num + 1, perimeter, reduceArea(area0, sum, c, reverse, sign))
      }
    }

## Tests

GeographicLib's Planimeter cases (Charles Karney, MIT; see NOTICE),
from its test_geodesic.py: polygons around the poles, across the
antimeridian, circling a pole more than once, reversed and unsigned
areas, edges added by azimuth and length, tentative points and edges,
and degenerate polygons.

    let near(a: Float64, b: Float64, tol: Float64): Boolean {
      (a - b).abs() <= tol
    }

    let geod = wgs84.geodesic();

    let planimeter(points: List<List<Float64>>): PolygonResult {
      let p = geod.polygon();
      for (let q of points) { p.addPoint(new LatLon(q[0], q[1])); }
      p.compute()
    }

    let polyLength(points: List<List<Float64>>): PolygonResult {
      let p = geod.polyline();
      for (let q of points) { p.addPoint(new LatLon(q[0], q[1])); }
      p.compute()
    }

    test("Planimeter0: around the poles, a diamond, an octant") {
      var r = planimeter([[89.0, 0.0], [89.0, 90.0], [89.0, 180.0], [89.0, 270.0]]);
      assert(near(r.perimeter, 631819.8745, 1.0e-4));
      assert(near(r.area, 24952305678.0, 1.0));
      r = planimeter([[-89.0, 0.0], [-89.0, 90.0], [-89.0, 180.0], [-89.0, 270.0]]);
      assert(near(r.perimeter, 631819.8745, 1.0e-4));
      assert(near(r.area, -24952305678.0, 1.0));
      r = planimeter([[0.0, -1.0], [-1.0, 0.0], [0.0, 1.0], [1.0, 0.0]]);
      assert(near(r.perimeter, 627598.2731, 1.0e-4));
      assert(near(r.area, 24619419146.0, 1.0));
      r = planimeter([[90.0, 0.0], [0.0, 0.0], [0.0, 90.0]]);
      assert(near(r.perimeter, 30022685.0, 1.0));
      assert(near(r.area, 63758202715511.0, 1.0));
      assert(r.count == 3);
      r = polyLength([[90.0, 0.0], [0.0, 0.0], [0.0, 90.0]]);
      assert(near(r.perimeter, 20020719.0, 1.0));
      assert(isNan(r.area));
    }

    test("Planimeter5: across a pole") {
      let r = planimeter([[89.0, 0.1], [89.0, 90.1], [89.0, -179.9]]);
      assert(near(r.perimeter, 539297.0, 1.0));
      assert(near(r.area, 12476152838.5, 1.0));
    }

    test("Planimeter6: longitudes a hair from the antimeridian") {
      let cases: List<List<List<Float64>>> = [
        [[9.0, -0.00000000000001], [9.0, 180.0], [9.0, 0.0]],
        [[9.0, 0.00000000000001], [9.0, 0.0], [9.0, 180.0]],
        [[9.0, 0.00000000000001], [9.0, 180.0], [9.0, 0.0]],
        [[9.0, -0.00000000000001], [9.0, 0.0], [9.0, 180.0]],
      ];
      for (let points of cases) {
        let r = planimeter(points);
        assert(near(r.perimeter, 36026861.0, 1.0));
        assert(near(r.area, 0.0, 1.0));
      }
    }

    test("Planimeter12: the Arctic Circle's latitude, both ways") {
      var r = planimeter([[66.562222222, 0.0], [66.562222222, 180.0], [66.562222222, 360.0]]);
      assert(near(r.perimeter, 10465729.0, 1.0));
      assert(near(r.area, 0.0, 1.0));
      r = planimeter([[66.562222222, -0.0], [66.562222222, -180.0], [66.562222222, -360.0]]);
      assert(near(r.perimeter, 10465729.0, 1.0));
      assert(near(r.area, 0.0, 1.0));
    }

    test("Planimeter13: circling a pole twice") {
      let r = planimeter([[89.0, -360.0], [89.0, -240.0], [89.0, -120.0], [89.0, 0.0], [89.0, 120.0], [89.0, 240.0]]);
      assert(near(r.perimeter, 1160741.0, 1.0));
      assert(near(r.area, 32415230256.0, 1.0));
    }

The total area of WGS84, which unsigned areas wrap around.

    let a0 = 510065621724088.5093;

    test("Planimeter15: reversed and unsigned, tentative points and edges") {
      let r = 18454562325.45119;
      let p = geod.polygon();
      p.addPoint(new LatLon(2.0, 1.0));
      p.addPoint(new LatLon(1.0, 2.0));
      assert(near(p.testPoint(new LatLon(3.0, 3.0), false, true).area, r, 0.5));
      assert(near(p.testPoint(new LatLon(3.0, 3.0), false, false).area, r, 0.5));
      assert(near(p.testPoint(new LatLon(3.0, 3.0), true, true).area, -r, 0.5));
      assert(near(p.testPoint(new LatLon(3.0, 3.0), true, false).area, a0 - r, 0.5));
      let inv = geod.inverse(new LatLon(1.0, 2.0), new LatLon(3.0, 3.0));
      assert(near(p.testEdge(inv.azi1, inv.s12, false, true).area, r, 0.5));
      assert(near(p.testEdge(inv.azi1, inv.s12, false, false).area, r, 0.5));
      assert(near(p.testEdge(inv.azi1, inv.s12, true, true).area, -r, 0.5));
      assert(near(p.testEdge(inv.azi1, inv.s12, true, false).area, a0 - r, 0.5));
      p.addPoint(new LatLon(3.0, 3.0));
      assert(near(p.compute(false, true).area, r, 0.5));
      assert(near(p.compute(false, false).area, r, 0.5));
      assert(near(p.compute(true, true).area, -r, 0.5));
      assert(near(p.compute(true, false).area, a0 - r, 0.5));
      assert(near(p.area0, a0, 0.5));
    }

    test("Planimeter19: degenerate polygons and polylines") {
      let p = geod.polygon();
      var r = p.compute();
      assert(r.area == 0.0 && r.perimeter == 0.0 && r.count == 0);
      r = p.testPoint(new LatLon(1.0, 1.0));
      assert(r.area == 0.0 && r.perimeter == 0.0 && r.count == 1);
      r = p.testEdge(90.0, 1000.0);
      assert(isNan(r.area) && isNan(r.perimeter));
      p.addPoint(new LatLon(1.0, 1.0));
      r = p.compute();
      assert(r.area == 0.0 && r.perimeter == 0.0);
      let l = geod.polyline();
      r = l.compute();
      assert(r.perimeter == 0.0);
      r = l.testPoint(new LatLon(1.0, 1.0));
      assert(r.perimeter == 0.0);
      r = l.testEdge(90.0, 1000.0);
      assert(isNan(r.perimeter));
      l.addPoint(new LatLon(1.0, 1.0));
      r = l.compute();
      assert(r.perimeter == 0.0);
      r = l.testEdge(90.0, 1000.0);
      assert(near(r.perimeter, 1000.0, 1.0e-10));
      r = l.testPoint(new LatLon(2.0, 2.0));
      assert(near(r.perimeter, 156876.149, 0.5e-3));
    }

    test("Planimeter21: circling a pole three and four times") {
      let lat = 45.0;
      let azi = 39.2144607176828184218;
      let s = 8420705.40957178156285;
      // The area of one circuit.
      let r = 39433884866571.4277;
      let p = geod.polygon();
      p.addPoint(new LatLon(lat, 60.0));
      p.addPoint(new LatLon(lat, 180.0));
      p.addPoint(new LatLon(lat, -60.0));
      p.addPoint(new LatLon(lat, 60.0));
      p.addPoint(new LatLon(lat, 180.0));
      p.addPoint(new LatLon(lat, -60.0));
      for (var i = 3; i <= 4; i += 1) {
        let k = i.toFloat64();
        p.addPoint(new LatLon(lat, 60.0));
        p.addPoint(new LatLon(lat, 180.0));
        assert(near(p.testPoint(new LatLon(lat, -60.0), false, true).area, k * r, 0.5));
        assert(near(p.testPoint(new LatLon(lat, -60.0), false, false).area, k * r, 0.5));
        assert(near(p.testPoint(new LatLon(lat, -60.0), true, true).area, -k * r, 0.5));
        assert(near(p.testPoint(new LatLon(lat, -60.0), true, false).area, -k * r + a0, 0.5));
        assert(near(p.testEdge(azi, s, false, true).area, k * r, 0.5));
        assert(near(p.testEdge(azi, s, false, false).area, k * r, 0.5));
        assert(near(p.testEdge(azi, s, true, true).area, -k * r, 0.5));
        assert(near(p.testEdge(azi, s, true, false).area, -k * r + a0, 0.5));
        p.addPoint(new LatLon(lat, -60.0));
        assert(near(p.compute(false, true).area, k * r, 0.5));
        assert(near(p.compute(false, false).area, k * r, 0.5));
        assert(near(p.compute(true, true).area, -k * r, 0.5));
        assert(near(p.compute(true, false).area, -k * r + a0, 0.5));
      }
    }

    test("Planimeter29: edges by azimuth and length") {
      let p = geod.polygon();
      p.addPoint(new LatLon(0.0, 0.0));
      p.addEdge(90.0, 1000.0);
      p.addEdge(0.0, 1000.0);
      p.addEdge(-90.0, 1000.0);
      assert(near(p.compute().area, 1000000.0, 0.01));
      assert(p.count == 4);
    }

Beyond GeographicLib's cases: the whole list at once, and clearing.

    test("area of a list of points, and clear") {
      let points = [new LatLon(89.0, 0.0), new LatLon(89.0, 90.0), new LatLon(89.0, 180.0), new LatLon(89.0, 270.0)];
      let r = geod.polygonArea(points);
      assert(near(r.area, 24952305678.0, 1.0) && r.count == 4);
      let p = geod.polygon();
      p.addPoint(new LatLon(10.0, 10.0));
      p.addPoint(new LatLon(11.0, 11.0));
      p.clear();
      assert(p.count == 0 && p.compute().perimeter == 0.0);
      // A line along the equator and back has no area.
      assert(near(geod.polygonArea([new LatLon(0.0, 0.0), new LatLon(0.0, 90.0)]).area, 0.0, 1.0e-3));
    }
