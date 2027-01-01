# Simplification

Fewer positions, the same shape within a tolerance: Douglas and
Peucker's algorithm, for lines and polygons' rings, by a named edge
model, as point in polygon takes them. `simplifyGeoJson` simplifies
any GeoJSON object, and `simplifyPath` Geodessa's own lines and
polygons, lists of `LatLon`s as `Geodesic.polygonArea` takes.

The tolerance is how far a dropped position may be from what's left:

- `GeodesicEdgeModel`: meters, along the ground, from the position to
  the nearest point of the geodesic edge that replaces it (the
  cross-track distance, or the distance to an end when the nearest
  point is there), found by iteration, to well under a micrometer.
- `RhumbEdgeModel`: meters too, from the position to the nearest point
  of the rhumb line that replaces it, along the geodesic between them.
- `planarEdges`: **degrees**, in the longitude and latitude plane, as
  GeoJSON's edges are, since straight lines there have no length in
  meters; a degree of longitude is shorter away from the equator. Use
  geodesic edges for meters.

A line keeps its ends. Between kept positions, the one farthest from
the edge joining them (the first, on ties) is kept if it's farther than
the tolerance, and the halves on either side of it are simplified the
same way. A tolerance of 0 drops only positions exactly on the edge
(planar ones; geodesic ones are found within rounding, so only
`Infinity` drops all but the ends for sure), and `Infinity` keeps only
the ends.

A ring keeps its first position, and the one farthest from it, and
each half between them is simplified as a line; if those two are all
that's left, the one farthest from their chords is kept too, so every
ring keeps at least three positions besides its closing one, four in
all, as GeoJSON needs. Rings with fewer stay as they are. Positions are
never moved or made: what's left is some of the positions given, in
order, with their altitudes, and a ring still ends where it starts.

Simplification works on each line and ring alone, so it can make a
ring cross itself, or a hole cross its exterior ring or another hole,
when the tolerance is large next to the gaps between them (the classic
limit of Douglas and Peucker's algorithm); a tolerance below half the
narrowest gap avoids that.

    export class InvalidTolerance(public message: String) extends GeodessaError {
      public toString(): String { message }
    }

Points and multipoints stay as they are, and so do foreign members and
properties; a `bbox` member is computed afresh for what's left, by the
same edge model (across the antimeridian if it was). A tolerance that's
negative or NaN throws an `InvalidTolerance`, and anything
`formatGeoJson` would refuse, an `InvalidGeoJson`.

    export let simplifyGeoJson(g: GeoJson, tolerance: Float64, edges: EdgeModel): GeoJson throws GeodessaError {
      try checkTolerance(tolerance);
      try checkGeoJson(g, "$");
      simplifyObject(g, new EdgeMeasure(edges), tolerance + 0.0)
    }

`closed` makes the points a ring, from the last back to the first, as
`Geodesic.polygonArea` takes them, so the first isn't repeated at the
end.

    export let simplifyPath(
      points: List<LatLon>, tolerance: Float64, edges: EdgeModel, closed: Boolean,
    ): List<LatLon> throws GeodessaError {
      try checkTolerance(tolerance);
      // Adding 0 makes -0 plain 0, which Temper orders after it.
      let kept = keptIndices(points, new EdgeMeasure(edges), tolerance + 0.0, closed);
      kept.map { i => points[i] }
    }

    let checkTolerance(tolerance: Float64): Void throws GeodessaError {
      if (isNan(tolerance) || lt0(tolerance)) { throw new InvalidTolerance("tolerance must be 0 or more"); }
    }

    let simplifyObject(g: GeoJson, m: EdgeMeasure, tolerance: Float64): GeoJson {
      when (g) {
        is LineString -> do {
          let line = simplifiedLine(g.positions, m, tolerance);
          new LineString(line, reboxed(g.bbox, new LineString(line), m), g.foreignMembers)
        }
        is MultiLineString -> do {
          let lines = g.lines.map { line => simplifiedLine(line, m, tolerance) };
          new MultiLineString(lines, reboxed(g.bbox, new MultiLineString(lines), m), g.foreignMembers)
        }
        is Polygon -> do {
          let rings = simplifiedRings(g.rings, m, tolerance);
          new Polygon(rings, reboxed(g.bbox, new Polygon(rings), m), g.foreignMembers)
        }
        is MultiPolygon -> do {
          let polygons = g.polygons.map { rings => simplifiedRings(rings, m, tolerance) };
          new MultiPolygon(polygons, reboxed(g.bbox, new MultiPolygon(polygons), m), g.foreignMembers)
        }
        is GeometryCollection -> do {
          let parts = g.geometries.map { part => simplifyObject(part, m, tolerance) as Geometry orelse panic() };
          new GeometryCollection(parts, reboxed(g.bbox, new GeometryCollection(parts), m), g.foreignMembers)
        }
        is Feature -> do {
          let geometry = g.geometry;
          var part: Geometry? = null;
          if (geometry != null) { part = simplifyObject(geometry, m, tolerance) as Geometry orelse panic(); }
          new Feature(part, g.properties, g.id, reboxed(g.bbox, new Feature(part, null), m), g.foreignMembers)
        }
        is FeatureCollection -> do {
          let features = g.features.map { f => simplifyObject(f, m, tolerance) as Feature orelse panic() };
          new FeatureCollection(features, reboxed(g.bbox, new FeatureCollection(features), m), g.foreignMembers)
        }
        else -> g;
      }
    }

A box computed afresh, if there was one, across the antimeridian if it
was.

    let reboxed(old: BoundingBox?, g: GeoJson, m: EdgeMeasure): BoundingBox? {
      if (old == null) { return null; }
      geoJsonBounds(g, m.edges, old.west > old.east)
    }

    let simplifiedLine(ps: List<Position>, m: EdgeMeasure, tolerance: Float64): List<Position> {
      let kept = keptIndices(ps.map { p => p.point }, m, tolerance, false);
      kept.map { i => ps[i] }
    }

A ring's positions but its closing one, simplified as a ring, and
closed again.

    let simplifiedRings(rings: List<List<Position>>, m: EdgeMeasure, tolerance: Float64): List<List<Position>> {
      rings.map { ring =>
        let open = ring.slice(0, ring.length - 1);
        let out = keptIndices(open.map { p => p.point }, m, tolerance, true).map { i => open[i] }.toListBuilder();
        out.add(ring[ring.length - 1]);
        out.toList()
      }
    }

## Distances

How far apart two points are, and how far a point is from an edge, in
the tolerance's terms: meters along the ground for geodesic and rhumb
edges, by geodesics, and degrees in the plane for planar edges.

The nearest point of a geodesic or rhumb edge is where the geodesic to
the point meets the edge at a right angle. From a guess `s` along the
edge, the geodesic from there to the point, `d` long at an angle `θ` to
the edge, says how much farther along the nearest point is: `R atan2(sin
(d / R) cos θ, cos (d / R))` on a sphere of radius `R`, nearly so on an
ellipsoid, so the steps shrink fast, kept within the edge's ends. The
first guess is the same step from the edge's start. For a point more
than a quarter of the way round the globe from an edge, this may find
a nearest point that's only nearer than the points around it.

    class EdgeMeasure {
      public edges: EdgeModel;
      /** Distances and azimuths, for edges that aren't planar. */
      private distances: Geodesic?;
      private radius: Float64;

      public constructor(edges: EdgeModel) {
        this.edges = edges;
        let geod: Geodesic? = when (edges) {
          is GeodesicEdgeModel -> edges.geodesic;
          is RhumbEdgeModel -> edges.rhumb.ellipsoid.geodesic();
          else -> null;
        };
        if (geod != null) {
          this.distances = geod.withOutputs({ class: GeodesicOutputs, distance: true, azimuths: true });
          this.radius = geod.ellipsoid.a;
        } else {
          this.distances = null;
          this.radius = 1.0;
        }
      }

      public between(a: LatLon, b: LatLon): Float64 {
        let geod = distances;
        if (geod == null) { return hypot(b.lon - a.lon, b.lat - a.lat); }
        geod.inverse(a, b).s12
      }

      public toEdge(a: LatLon, b: LatLon, p: LatLon): Float64 {
        let geod = distances;
        if (geod == null) { return planarToEdge(a, b, p); }
        let model = edges;
        var length = 0.0;
        var heading = 0.0;
        var geodesicLine: GeodesicLine? = null;
        var rhumbLine: RhumbLine? = null;
        if (model is GeodesicEdgeModel) {
          let line = model.geodesic.inverseLine(a, b);
          length = line.distance;
          heading = line.azi1;
          geodesicLine = line;
        } else if (model is RhumbEdgeModel) {
          let r = model.rhumb.inverse(a, b);
          length = r.s12;
          heading = r.azi12;
          rhumbLine = model.rhumb.line(a, r.azi12);
        }
        let start = geod.inverse(a, p);
        var best = start.s12;
        if (!(length > 0.0)) { return best; }
        best = best.min(geod.inverse(b, p).s12);
        var s = clamped(along(start.s12, start.azi1 - heading), length);
        for (var i = 0; i < 30; i += 1) {
          var q = a;
          let gl = geodesicLine;
          let rl = rhumbLine;
          if (gl != null) {
            let r = gl.position(s);
            q = r.point2;
            heading = r.azi2;
          } else if (rl != null) {
            q = rl.position(s).point2;
          }
          let r = geod.inverse(q, p);
          best = best.min(r.s12);
          let next = clamped(s + along(r.s12, r.azi1 - heading), length);
          if ((next - s).abs() <= 1.0e-8) { break; }
          s = next;
        }
        best
      }

How far along the edge the nearest point is, from where the geodesic
to the point leaves at `theta` to the edge, `d` long.

      private along(d: Float64, theta: Float64): Float64 {
        let sigma = d / radius;
        radius * (sigma.sin() * sincosd(theta).c).atan2(sigma.cos())
      }
    }

    let clamped(s: Float64, length: Float64): Float64 { s.max(0.0).min(length) }

In the plane: to the nearer end when the point is beyond one, and
otherwise by the cross product, whose sign is exact (see
orientation.temper.md), so a point is 0 from an edge exactly when it's
on it.

    let planarToEdge(a: LatLon, b: LatLon, p: LatLon): Float64 {
      let dx = b.lon - a.lon;
      let dy = b.lat - a.lat;
      let px = p.lon - a.lon;
      let py = p.lat - a.lat;
      if (px * dx + py * dy <= 0.0) { return hypot(px, py); }
      let qx = p.lon - b.lon;
      let qy = p.lat - b.lat;
      if (qx * dx + qy * dy >= 0.0) { return hypot(qx, qy); }
      orient2d(a.lon, a.lat, b.lon, b.lat, p.lon, p.lat).abs() / hypot(dx, dy)
    }

## Douglas and Peucker

The indices of the positions kept, in order: a line's ends, or a
ring's first position and the one farthest from it, and between kept
positions, the farthest from the edge joining them, if it's farther
than the tolerance, found with a stack of spans to simplify rather than
recursion, which long lines would take deep.

    let keptIndices(ps: List<LatLon>, m: EdgeMeasure, tolerance: Float64, closed: Boolean): List<Int> {
      let n = ps.length;
      let keep = new ListBuilder<Boolean>();
      for (var i = 0; i < n; i += 1) { keep.add(n < 3); }
      if (n >= 3) {
        keep[0] = true;
        if (!closed) {
          keep[n - 1] = true;
          keepFarthest(ps, m, tolerance, 0, n - 1, keep);
        } else {
          var far = 0;
          var farthest = 0.0;
          for (var i = 1; i < n; i += 1) {
            let d = m.between(ps[0], ps[i]);
            if (d > farthest) {
              far = i;
              farthest = d;
            }
          }
          if (far == 0) {
            // Every position the same: nothing to choose.
            for (var i = 0; i < n; i += 1) { keep[i] = true; }
          } else {
            keep[far] = true;
            keepFarthest(ps, m, tolerance, 0, far, keep);
            keepFarthest(ps, m, tolerance, far, n, keep);
            var count = 0;
            for (let k of keep.toList()) { if (k) { count += 1; } }
            if (count < 3) {
              // A third, the farthest from the chords.
              var third = -1;
              var best = -1.0;
              for (var i = 1; i < n; i += 1) {
                if (i == far) { continue; }
                let d = if (i < far) { m.toEdge(ps[0], ps[far], ps[i]) } else { m.toEdge(ps[far], ps[0], ps[i]) };
                if (d > best) {
                  third = i;
                  best = d;
                }
              }
              keep[third] = true;
            }
          }
        }
      }
      let out = new ListBuilder<Int>();
      for (var i = 0; i < n; i += 1) { if (keep[i]) { out.add(i); } }
      out.toList()
    }

Between `from` and `to`, `to` taken round to the start for a ring's
last span.

    let keepFarthest(ps: List<LatLon>, m: EdgeMeasure, tolerance: Float64, from: Int, to: Int, keep: ListBuilder<Boolean>): Void {
      let n = ps.length;
      let spans = new ListBuilder<Int>();
      spans.add(from);
      spans.add(to);
      while (spans.length > 0) {
        let hi = spans.removeLast();
        let lo = spans.removeLast();
        if (hi - lo < 2) { continue; }
        let a = ps[lo];
        let b = ps[hi % n];
        var far = -1;
        var farthest = -1.0;
        for (var i = lo + 1; i < hi; i += 1) {
          let d = m.toEdge(a, b, ps[i]);
          if (d > farthest) {
            far = i;
            farthest = d;
          }
        }
        if (farthest > tolerance) {
          keep[far] = true;
          spans.add(lo);
          spans.add(far);
          spans.add(far);
          spans.add(hi);
        }
      }
    }

## Tests

    let lls(points: List<List<Float64>>): List<LatLon> { points.map { p => new LatLon(p[0], p[1]) } }

    let keptText(points: List<LatLon>): String {
      points.map { p => "${p.lat.toString()},${p.lon.toString()}" }.join(" ") { (s: String): String => s }
    }

    let simplified(points: List<List<Float64>>, tolerance: Float64, edges: EdgeModel, closed: Boolean): String {
      keptText(simplifyPath(lls(points), tolerance, edges, closed) orelse panic())
    }

    let simplifiedText(text: String, tolerance: Float64, edges: EdgeModel): String {
      formatGeoJson(simplifyGeoJson(parseGeoJson(text) orelse panic(), tolerance, edges) orelse panic()) orelse panic()
    }

    let toleranceProblem(tolerance: Float64): String {
      do {
        simplifyPath([], tolerance, planarEdges, false);
        "ok"
      } catch (e) {
        when (e) {
          is InvalidTolerance -> e.toString();
          else -> "other error";
        }
      }
    }

Spikes stay and collinear runs go; a tiny tolerance keeps everything
not exactly on an edge, and an infinite one only the ends.

    test("planar lines: spikes, collinear runs, and the tolerance's extremes") {
      let straight = [[0.0, 0.0], [0.0, 1.0], [0.0, 2.0], [0.0, 3.0]];
      assert(simplified(straight, 0.0, planarEdges, false) == "0.0,0.0 0.0,3.0");
      let spike = [[0.0, 0.0], [0.0, 1.0], [5.0, 1.5], [0.0, 2.0], [0.0, 3.0]];
      assert(simplified(spike, 1.0, planarEdges, false) == "0.0,0.0 5.0,1.5 0.0,3.0");
      assert(simplified(spike, 5.0, planarEdges, false) == "0.0,0.0 0.0,3.0");
      let zigzag = [[0.0, 0.0], [1.0, 1.0], [0.0, 2.0], [1.0, 3.0], [0.0, 4.0], [0.5, 5.0]];
      assert(simplified(zigzag, 1.0e-9, planarEdges, false) == "0.0,0.0 1.0,1.0 0.0,2.0 1.0,3.0 0.0,4.0 0.5,5.0");
      assert(simplified(zigzag, Infinity, planarEdges, false) == "0.0,0.0 0.5,5.0");
      // Distances to the edge's segment, not its line: a point past
      // the end is as far as the end.
      assert(simplified([[0.0, 0.0], [0.0, 3.0], [0.0, 1.0]], 1.5, planarEdges, false) == "0.0,0.0 0.0,3.0 0.0,1.0");
      assert(simplified([[0.0, 0.0], [0.0, 3.0], [0.0, 1.0]], 2.5, planarEdges, false) == "0.0,0.0 0.0,1.0");
      // Two positions, one, or none: as they are.
      assert(simplified([[0.0, 0.0], [1.0, 1.0]], Infinity, planarEdges, false) == "0.0,0.0 1.0,1.0");
      assert(simplified([[1.0, 1.0]], 1.0, planarEdges, false) == "1.0,1.0");
      assert(simplified([], 1.0, planarEdges, false) == "");
      // A closed line keeps both ends, the same position.
      assert(simplified([[0.0, 0.0], [1.0, 0.0], [1.0, 1.0], [0.0, 0.0]], Infinity, planarEdges, false) == "0.0,0.0 0.0,0.0");
    }

Rings keep their first position, and at least three in all.

    test("planar rings keep three positions or more") {
      let square = [[0.0, 0.0], [0.0, 1.0], [0.0, 2.0], [1.0, 2.0], [2.0, 2.0], [2.0, 1.0], [2.0, 0.0], [1.0, 0.0]];
      assert(simplified(square, 0.0, planarEdges, true) == "0.0,0.0 0.0,2.0 2.0,2.0 2.0,0.0");
      assert(simplified(square, Infinity, planarEdges, true) == "0.0,0.0 0.0,2.0 2.0,2.0");
      let triangle = [[0.0, 0.0], [0.0, 2.0], [1.0, 1.0]];
      assert(simplified(triangle, Infinity, planarEdges, true) == "0.0,0.0 0.0,2.0 1.0,1.0");
      assert(simplified([[0.0, 0.0], [0.0, 2.0]], Infinity, planarEdges, true) == "0.0,0.0 0.0,2.0");
      // A dent smaller than the tolerance goes; a bigger one stays.
      let dented = [[0.0, 0.0], [0.0, 4.0], [4.0, 4.0], [4.0, 2.5], [3.0, 2.0], [4.0, 1.5], [4.0, 0.0]];
      // The second half runs from (4, 4) back to the start, so (4, 0)
      // stays, then the dent's tip, 1 from the side, then the rest.
      assert(simplified(dented, 1.1, planarEdges, true) == "0.0,0.0 0.0,4.0 4.0,4.0 4.0,0.0");
      assert(simplified(dented, 0.9, planarEdges, true) == "0.0,0.0 0.0,4.0 4.0,4.0 3.0,2.0 4.0,0.0");
      assert(simplified(dented, 0.5, planarEdges, true) == "0.0,0.0 0.0,4.0 4.0,4.0 4.0,2.5 3.0,2.0 4.0,1.5 4.0,0.0");
    }

    test("GeoJSON: every kind, altitudes, foreign members, and bbox") {
      let point = "{\"type\":\"Point\",\"coordinates\":[1.0,2.0]}";
      assert(simplifiedText(point, Infinity, planarEdges) == point);
      let multipoint = "{\"type\":\"MultiPoint\",\"coordinates\":[[1.0,2.0],[1.0,2.0],[3.0,4.0]]}";
      assert(simplifiedText(multipoint, Infinity, planarEdges) == multipoint);
      let line = "{\"type\":\"LineString\",\"coordinates\":[[0.0,0.0,5.0],[1.0,0.0,6.0],[2.0,0.0,7.0],[2.0,3.0,8.0]],\"title\":\"kept\"}";
      assert(simplifiedText(line, 0.0, planarEdges) == "{\"type\":\"LineString\",\"coordinates\":[[0.0,0.0,5.0],[2.0,0.0,7.0],[2.0,3.0,8.0]],\"title\":\"kept\"}") { simplifiedText(line, 0.0, planarEdges) }
      let lines = "{\"type\":\"MultiLineString\",\"coordinates\":[[[0.0,0.0],[1.0,0.0],[2.0,0.0]],[[5.0,5.0],[6.0,6.0]]]}";
      assert(simplifiedText(lines, 0.0, planarEdges) == "{\"type\":\"MultiLineString\",\"coordinates\":[[[0.0,0.0],[2.0,0.0]],[[5.0,5.0],[6.0,6.0]]]}");
      // RFC 7946's polygon with a hole, with points along its sides.
      let polygon = "{\"type\":\"Polygon\",\"bbox\":[99.0,-1.0,102.0,2.0],\"coordinates\":[[[100.0,0.0],[100.5,0.0],[101.0,0.0],[101.0,1.0],[100.0,1.0],[100.0,0.0]],[[100.8,0.8],[100.8,0.5],[100.8,0.2],[100.2,0.2],[100.2,0.8],[100.8,0.8]]]}";
      assert(simplifiedText(polygon, 0.0, planarEdges) == "{\"type\":\"Polygon\",\"bbox\":[100.0,0.0,101.0,1.0],\"coordinates\":[[[100.0,0.0],[101.0,0.0],[101.0,1.0],[100.0,1.0],[100.0,0.0]],[[100.8,0.8],[100.8,0.2],[100.2,0.2],[100.2,0.8],[100.8,0.8]]]}") { simplifiedText(polygon, 0.0, planarEdges) }
      let multipolygon = "{\"type\":\"MultiPolygon\",\"coordinates\":[[[[0.0,0.0],[1.0,0.0],[2.0,0.0],[2.0,2.0],[0.0,2.0],[0.0,0.0]]]]}";
      assert(simplifiedText(multipolygon, 0.0, planarEdges) == "{\"type\":\"MultiPolygon\",\"coordinates\":[[[[0.0,0.0],[2.0,0.0],[2.0,2.0],[0.0,2.0],[0.0,0.0]]]]}");
      let feature = "{\"type\":\"FeatureCollection\",\"features\":[{\"type\":\"Feature\",\"id\":7,\"geometry\":{\"type\":\"GeometryCollection\",\"geometries\":[{\"type\":\"LineString\",\"coordinates\":[[0.0,0.0],[0.0,1.0],[0.0,2.0]]}]},\"properties\":{\"name\":\"x\"}},{\"type\":\"Feature\",\"geometry\":null,\"properties\":null}]}";
      assert(simplifiedText(feature, 0.0, planarEdges) == "{\"type\":\"FeatureCollection\",\"features\":[{\"type\":\"Feature\",\"id\":7,\"geometry\":{\"type\":\"GeometryCollection\",\"geometries\":[{\"type\":\"LineString\",\"coordinates\":[[0.0,0.0],[0.0,2.0]]}]},\"properties\":{\"name\":\"x\"}},{\"type\":\"Feature\",\"geometry\":null,\"properties\":null}]}") { simplifiedText(feature, 0.0, planarEdges) }
    }

    test("tolerances that can't be") {
      assert(toleranceProblem(-1.0) == "tolerance must be 0 or more") { toleranceProblem(-1.0) }
      assert(toleranceProblem(NaN) == "tolerance must be 0 or more");
      assert(toleranceProblem(0.0) == "ok");
      assert(simplified([[0.0, 0.0], [0.0, 1.0], [0.0, 2.0]], -0.0, planarEdges, false) == "0.0,0.0 0.0,2.0");
      let refused = do {
        simplifyGeoJson(new LineString([new Position(new LatLon(0.0, 0.0))]), 1.0, planarEdges);
        "ok"
      } catch (e) {
        when (e) {
          is InvalidGeoJson -> e.toString();
          else -> "other error";
        }
      };
      assert(refused == "a line string needs 2 or more positions at $['coordinates']") { refused }
    }

Meters along the ground: positions on a geodesic are within rounding
of it, so geodesic edges drop them, as rhumb and planar edges don't; and
the other way round for a rhumb line's. A position a known distance
from an edge's middle, along the perpendicular geodesic, is that far
from the edge, and stays or goes as the tolerance says.

    test("geodesic and rhumb edges, in meters") {
      let geodesicEdges = new GeodesicEdgeModel(wgs84.geodesic());
      let rhumbEdges = new RhumbEdgeModel(wgs84.rhumb());
      let jfk = new LatLon(40.6, -73.8);
      let cdg = new LatLon(49.01666667, 2.55);
      let alongGeodesic = wgs84.geodesic().waypoints(jfk, cdg, 9);
      assert((simplifyPath(alongGeodesic, 1.0e-3, geodesicEdges, false) orelse panic()).length == 2);
      assert((simplifyPath(alongGeodesic, 1.0e-3, rhumbEdges, false) orelse panic()).length > 2);
      assert((simplifyPath(alongGeodesic, 1.0e-3, planarEdges, false) orelse panic()).length > 2);
      let alongRhumb = wgs84.rhumb().waypoints(jfk, cdg, 9);
      assert((simplifyPath(alongRhumb, 1.0e-3, rhumbEdges, false) orelse panic()).length == 2);
      assert((simplifyPath(alongRhumb, 1.0e-3, geodesicEdges, false) orelse panic()).length > 2);
      // Across the antimeridian.
      let ferry = wgs84.geodesic().waypoints(new LatLon(45.0, 170.0), new LatLon(46.0, -170.0), 5);
      assert((simplifyPath(ferry, 1.0e-3, geodesicEdges, false) orelse panic()).length == 2);
      // 100 m off the middle of each kind of edge.
      let geod = wgs84.geodesic();
      let g = geod.inverse(jfk, cdg);
      let gm = geod.line(jfk, g.azi1).position(g.s12 / 2.0);
      let offG = geod.direct(gm.point2, gm.azi2 + 90.0, 100.0).point2;
      assert(simplified([[jfk.lat, jfk.lon], [offG.lat, offG.lon], [cdg.lat, cdg.lon]], 99.0, geodesicEdges, false).split(" ").length == 3);
      assert(simplified([[jfk.lat, jfk.lon], [offG.lat, offG.lon], [cdg.lat, cdg.lon]], 101.0, geodesicEdges, false).split(" ").length == 2);
      let m = new EdgeMeasure(geodesicEdges);
      assert((m.toEdge(jfk, cdg, offG) - 100.0).abs() < 1.0e-6) { m.toEdge(jfk, cdg, offG).toString() }
      let r = wgs84.rhumb().inverse(jfk, cdg);
      let rm = wgs84.rhumb().line(jfk, r.azi12).position(r.s12 / 2.0).point2;
      let offR = geod.direct(rm, r.azi12 - 90.0, 100.0).point2;
      let mr = new EdgeMeasure(rhumbEdges);
      assert((mr.toEdge(jfk, cdg, offR) - 100.0).abs() < 1.0e-6) { mr.toEdge(jfk, cdg, offR).toString() }
      assert(simplified([[jfk.lat, jfk.lon], [offR.lat, offR.lon], [cdg.lat, cdg.lon]], 101.0, rhumbEdges, false).split(" ").length == 2);
      // Past an end, the distance to the end.
      let past = geod.direct(cdg, g.azi2, 5000.0).point2;
      assert((m.toEdge(jfk, cdg, past) - 5000.0).abs() < 1.0e-6) { m.toEdge(jfk, cdg, past).toString() }
      assert((m.toEdge(jfk, jfk, cdg) - g.s12).abs() < 1.0e-6);
      // A ring around a city, simplified to three positions or more.
      let ring = simplifyPath(geod.waypoints(jfk, cdg, 4).slice(0, 3), Infinity, geodesicEdges, true) orelse panic();
      assert(ring.length == 3);
    }

The README's example.

    test("README") {
      let path = parseGeoJson("{\"type\":\"LineString\",\"coordinates\":[[0,0],[1,0.0001],[2,0],[2,1]]}") orelse panic();
      let text = formatGeoJson(simplifyGeoJson(path, 100.0, new GeodesicEdgeModel(wgs84.geodesic())) orelse panic()) orelse panic();
      assert(text == "{\"type\":\"LineString\",\"coordinates\":[[0.0,0.0],[2.0,0.0],[2.0,1.0]]}") { text }
    }

Cases from scripts/simplify.py (simplify-cases.temper.md): planar ones
decided in exact rational arithmetic, and geodesic and rhumb ones on a
sphere, by vector algebra and by minimizing along the rhumb line,
sharing no code with these. Rings go through `simplifyGeoJson` too, as
polygons, closed.

    test("generated cases") {
      let sphere = Ellipsoid.sphere(6371008.8) orelse panic();
      let geodesicEdges = new GeodesicEdgeModel(sphere.geodesic());
      let rhumbEdges = new RhumbEdgeModel(sphere.rhumb());
      let failures = new ListBuilder<String>();
      var points: List<LatLon> = [];
      var edges: EdgeModel = planarEdges;
      var tolerance = 0.0;
      var ring = false;
      var name = "";
      var count = 0;
      for (let line of simplifyCaseText.split("\n")) {
        if (line == "") { continue; }
        let v = line.split(" ");
        if (v[0] == "keep") {
          count += 1;
          let want = v.slice(1, v.length).join(" ") { (s: String): String => s };
          let got = keptIndices(points, new EdgeMeasure(edges), tolerance, ring).join(" ") { (i: Int): String => i.toString() };
          if (got != want) { failures.add("${name}: ${got}, not ${want}"); }
          if (ring) {
            let closed = points.map { p => new Position(p) }.toListBuilder();
            closed.add(closed[0]);
            let out = simplifyGeoJson(new Polygon([closed.toList()]), tolerance, edges) orelse panic();
            let kept = (out as Polygon orelse panic()).rings[0];
            let wantCount = v.length;
            if (kept.length != wantCount || kept[0].lat != kept[kept.length - 1].lat || kept[0].lon != kept[kept.length - 1].lon) { failures.add("${name}: GeoJSON ring"); }
          }
        } else {
          let n = v.map { x => x.toFloat64() orelse NaN };
          name = "${v[0]} ${v[1]} ${v[2]} ${v[3]} ${v[4]}";
          edges = when (v[0]) {
            "planar" -> planarEdges;
            "geodesic" -> geodesicEdges;
            else -> rhumbEdges;
          };
          ring = v[1] == "ring";
          tolerance = n[2];
          let out = new ListBuilder<LatLon>();
          for (var i = 3; i + 1 < n.length; i += 2) { out.add(new LatLon(n[i], n[i + 1])); }
          points = out.toList();
        }
      }
      assert(count > 150) { count.toString() }
      let shown = failures.toList().slice(0, failures.length.min(5)).join("; ") { (s: String): String => s };
      assert(failures.length == 0) { "${failures.length.toString()} failures: ${shown}" }
    }

Whether a position is on a planar edge is decided exactly (see
orientation.temper.md), so a tolerance of 0 drops exactly those
positions, even where the differences round; cases from
scripts/orientation.py (orientation-cases.temper.md).

    test("planar: positions within rounding of an edge") {
      // On the line y = 3x, exactly, though the differences round.
      let on = [[3.0 * 1234.5000000000064, 1234.5000000000064], [3.0 * 98.76562500000034, 98.76562500000034], [3.0 * 3.051757812500007e-5, 3.051757812500007e-5]];
      assert(simplified(on, 0.0, planarEdges, false) == "${on[0][0].toString()},${on[0][1].toString()} ${on[2][0].toString()},${on[2][1].toString()}");
      let failures = new ListBuilder<String>();
      var count = 0;
      for (let line of windCaseText.split("\n")) {
        let v = line.split(" ");
        if (v[0] != "onedge") { continue; }
        let n = v.slice(1, v.length).map { x => x.toFloat64() orelse panic() };
        let d = planarToEdge(new LatLon(n[1], n[2]), new LatLon(n[3], n[4]), new LatLon(n[5], n[6]));
        count += 1;
        if (isZero(d) != (n[0] == 1.0)) { failures.add("${line}: ${d.toString()}"); }
      }
      assert(count >= 120) { count.toString() }
      let shown = failures.toList().slice(0, failures.length.min(5)).join("; ") { (s: String): String => s };
      assert(failures.length == 0) { "${failures.length.toString()} failures: ${shown}" }
    }
