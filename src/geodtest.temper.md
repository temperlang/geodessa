# GeodTest conformance

A sample of Karney's test set for geodesics on WGS84: every 500th
geodesic of each of its nine groups, 1,000 in all, from
[the generated cases](geodtest-cases.temper.md). The set's values come
from high-precision arithmetic, exact to far below a double's
precision, so they measure Geodessa's own error.

For each geodesic, both problems are solved and compared:

- **Inverse:** from the two points, the distance `s12` and the
  azimuths `azi1` and `azi2`, in meters on the ground (the angle times
  the reduced length `m12`, which is how far point 2 moves when the
  azimuth turns). The inverse problem's other outputs are
  ill-conditioned where `m12` is near 0 (nearly antipodal points and
  geodesics between vertices, where many geodesics join the same two
  points), so they're checked by the direct problem instead.
- **Direct:** from point 1, `azi1`, and `s12`, the position of point 2
  (in meters on the ground), `azi2` (weighted as above), `m12`, and
  the area `S12` between the geodesic and the equator.

GeographicLib's documented accuracy for these, in doubles, is about 15
nm. The limits here are 100 nm, leaving room for hosts' `sin`, `cos`,
and `atan2`, which differ by an ulp or so, and 2 m² for areas, which
reach 2.5 × 10¹⁴ m², so 2 m² is about 10⁻¹⁴ of them. A test fails if
any error passes its limit, and logs the largest errors of each group
either way (shown by `temper test -v`).

One exception: for geodesics with ends near opposite poles, the area
is off by up to about 1,600 m² in this sample. GeographicLib's own
Python implementation, version 2.1, gives the same errors on the same
lines, so it's the double-precision method, not the port; the limit for
that group is 2,000 m².

    class Errors {
      public var inverseDistance: Float64 = 0.0;
      public var inverseAzimuth: Float64 = 0.0;
      public var reducedLength: Float64 = 0.0;
      public var area: Float64 = 0.0;
      public var directPosition: Float64 = 0.0;
      public var directAzimuth: Float64 = 0.0;
      public var count: Int = 0;
    }

    let meters = Float64.pi / 180.0 * 6378137.0;

    let azimuthError(got: Float64, expected: Float64, m12: Float64): Float64 {
      // The error in radians times the reduced length.
      angDiff(got, expected).s.abs() * Float64.pi / 180.0 * m12.abs()
    }

    let measure(group: String): Errors {
      let geod = wgs84.geodesic();
      let errors = new Errors();
      for (let line of group.split("\n")) {
        if (line == "") { continue; }
        let v = line.split(" ");
        let point1 = new LatLon(v[0].toFloat64() orelse panic(), v[1].toFloat64() orelse panic());
        let azi1 = v[2].toFloat64() orelse panic();
        let lat2 = v[3].toFloat64() orelse panic();
        let lon2 = v[4].toFloat64() orelse panic();
        let point2 = new LatLon(lat2, lon2);
        let azi2 = v[5].toFloat64() orelse panic();
        let s12 = v[6].toFloat64() orelse panic();
        let m12 = v[8].toFloat64() orelse panic();
        let area = v[9].toFloat64() orelse panic();
        errors.count += 1;
        let inv = geod.inverse(point1, point2);
        errors.inverseDistance = errors.inverseDistance.max((inv.s12 - s12).abs());
        errors.inverseAzimuth = errors.inverseAzimuth
          .max(azimuthError(inv.azi1, azi1, m12))
          .max(azimuthError(inv.azi2, azi2, m12));
        let dir = geod.direct(point1, azi1, s12);
        let dlat = (dir.point2.lat - lat2) * meters;
        let dlon = angDiff(dir.point2.lon, lon2).s * meters * sincosd(lat2).c;
        errors.directPosition = errors.directPosition.max(hypot(dlat, dlon));
        errors.directAzimuth = errors.directAzimuth.max(azimuthError(dir.azi2, azi2, m12));
        errors.reducedLength = errors.reducedLength.max((dir.m12 - m12).abs());
        errors.area = errors.area.max((dir.area12 - area).abs());
      }
      errors
    }

    let limit = 100.0e-9;

    let nm(x: Float64): String { (x * 1.0e9).round().toString() }

Checks a group, giving a report of its largest errors when one is
over its limit, or the empty string, and logging them either way: in nanometers (and the area's in square meters).

    let check(name: String, group: String, areaLimit: Float64 = 2.0): String {
      let e = measure(group);
      let summary = (
        "GeodTest ${name} (${e.count.toString()}): inverse s12 ${nm(e.inverseDistance)} nm, azi ${nm(e.inverseAzimuth)} nm; direct position ${nm(e.directPosition)} nm, azi2 ${nm(e.directAzimuth)} nm, m12 ${nm(e.reducedLength)} nm, S12 ${e.area.toString()} m2"
      );
      console.log(summary);
      let ok = e.count > 0 &&
        e.inverseDistance < limit &&
        e.inverseAzimuth < limit &&
        e.reducedLength < limit &&
        e.area < areaLimit &&
        e.directPosition < limit &&
        e.directAzimuth < limit;
      if (ok) { "" } else { summary }
    }

    test("GeodTest: random") {
      let report = check("random", geodtestRandom);
      assert(report == "") { report }
    }
    test("GeodTest: nearly antipodal") {
      let report = check("antipodal", geodtestAntipodal);
      assert(report == "") { report }
    }
    test("GeodTest: short") {
      let report = check("short", geodtestShort);
      assert(report == "") { report }
    }
    test("GeodTest: one end near a pole") {
      let report = check("onePole", geodtestOnePole);
      assert(report == "") { report }
    }
    test("GeodTest: ends near opposite poles") {
      let report = check("twoPoles", geodtestTwoPoles, 2000.0);
      assert(report == "") { report }
    }
    test("GeodTest: nearly meridional") {
      let report = check("meridional", geodtestMeridional);
      assert(report == "") { report }
    }
    test("GeodTest: nearly equatorial") {
      let report = check("equatorial", geodtestEquatorial);
      assert(report == "") { report }
    }
    test("GeodTest: between vertices") {
      let report = check("betweenVertices", geodtestBetweenVertices);
      assert(report == "") { report }
    }
    test("GeodTest: ending near vertices") {
      let report = check("nearVertices", geodtestNearVertices);
      assert(report == "") { report }
    }
