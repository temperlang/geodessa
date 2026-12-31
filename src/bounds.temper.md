# Bounding boxes

The smallest box of latitudes and longitudes holding a shape, for a
named edge model, as point in polygon takes them: `geoJsonBounds` for
any GeoJSON object, and `pathBounds` for Geodessa's own polygons and
lines, lists of `LatLon`s as `Geodesic.polygonArea` takes. Either gives
a `BoundingBox`, ready to put in a GeoJSON object's `bbox`, or null for
a shape with no positions.

- `planarEdges`: the positions' extremes, since straight edges in
  longitude and latitude never go beyond their ends.
- `GeodesicEdgeModel`: geodesics bulge poleward, so an edge's highest or
  lowest point may be between its ends (the geodesic from (60, 0) to
  (60, 90) passes 67.8°N); each edge's latitude extreme is found from
  Clairaut's relation, exactly.
- `RhumbEdgeModel`: a rhumb line keeps one heading, so its latitude only
  rises or only falls, and its ends are its extremes.

Geodesic and rhumb edges go the short way in longitude, as point in
polygon has them, and a ring around a pole holds it, by the right-hand
rule: the box then reaches the pole, and goes all the way round in
longitude, as RFC 7946 section 5.3 writes such boxes (`[-180, south,
180, 90]`). A ring through a pole only reaches it.

With `acrossAntimeridian`, the box may cross the antimeridian, with
`west` past `east`, as RFC 7946 section 5.2 writes boxes, whenever
that's narrower: a shape cut in two at the antimeridian, from 170°E to
180° and from 180° to 170°W, gets a box from 170°E to 170°W, 20° wide,
not one 360° wide. Longitudes are then in [-180, 180]. Without it, the
box doesn't cross: geodesic and rhumb shapes across the antimeridian
get every longitude, and planar ones take their longitudes as plain
numbers, even beyond ±180, as planar edges do.

Altitudes go in the box when some position has one: the lowest and
highest.

    export let geoJsonBounds(g: GeoJson, edges: EdgeModel, acrossAntimeridian: Boolean = false): BoundingBox? {
      let b = new BoundsBuilder(edges);
      b.addGeoJson(g);
      b.box(acrossAntimeridian)
    }

`closed` makes the points a ring, from the last back to the first, as
`Geodesic.polygonArea` takes them.

    export let pathBounds(
      points: List<LatLon>, edges: EdgeModel, closed: Boolean, acrossAntimeridian: Boolean = false,
    ): BoundingBox? {
      let b = new BoundsBuilder(edges);
      let positions = points.map { p => new Position(p) };
      if (closed) { b.addRings([positions]); } else { b.addPath(positions); }
      b.box(acrossAntimeridian)
    }

## Gathering

Latitudes are kept as a range, and longitudes as arcs of the circle,
each going east from `start`, in [-180, 180), to `end`, unrolled past
it, ending at `endLon`, the arc's own end longitude, exactly, so a box
side is always a position's longitude. Planar edges' longitudes are
kept as plain numbers too, for boxes that don't cross.

    class LonArc(public start: Float64, public end: Float64, public endLon: Float64) {}

    /** A longitude in [-180, 180), as an arc's start. */
    let westLon(x: Float64): Float64 {
      let r = remainder360(x);
      if (r == 180.0) { -180.0 } else if (isZero(r)) { 0.0 } else { r }
    }

    /** A longitude in (-180, 180], as an arc's end. */
    let eastLon(x: Float64): Float64 {
      let r = remainder360(x);
      if (r == -180.0) { 180.0 } else if (isZero(r)) { 0.0 } else { r }
    }

    class BoundsBuilder {
      public edges: EdgeModel;
      public wraps: Boolean;
      public var count: Int = 0;
      public var south: Float64 = Infinity;
      public var north: Float64 = -Infinity;
      public var west: Float64 = Infinity;
      public var east: Float64 = -Infinity;
      public var low: Float64 = Infinity;
      public var high: Float64 = -Infinity;
      public var full: Boolean = false;
      public arcs: ListBuilder<LonArc> = new ListBuilder<LonArc>();

      public constructor(edges: EdgeModel) {
        this.edges = edges;
        this.wraps = !(edges is PlanarEdgeModel);
      }

      public addLat(lat: Float64): Void {
        south = south.min(lat);
        north = north.max(lat);
      }

      public addPosition(p: Position): Void {
        count += 1;
        addLat(p.lat);
        west = west.min(p.lon);
        east = east.max(p.lon);
        let altitude = p.altitude;
        if (altitude != null) {
          low = low.min(altitude);
          high = high.max(altitude);
        }
        // A pole's longitude means nothing on edges that wrap.
        if (!wraps || p.lat.abs() != 90.0) {
          let w = westLon(p.lon);
          arcs.add(new LonArc(w, w, w));
        }
      }

An arc from longitude `from`, `length` degrees east to `to`.

      public addSpan(from: Float64, to: Float64, length: Float64): Void {
        if (!(length < 360.0)) {
          full = true;
          return;
        }
        let start = westLon(from);
        if (isZero(length)) {
          arcs.add(new LonArc(start, start, start));
          return;
        }
        let endLon = eastLon(to);
        arcs.add(new LonArc(start, if (endLon > start) { endLon } else { endLon + 360.0 }, endLon));
      }

      public addEdge(a: LatLon, b: LatLon): Void {
        if (!wraps) {
          addSpan(a.lon.min(b.lon), a.lon.max(b.lon), (b.lon - a.lon).abs());
          return;
        }
        // An edge from a pole runs along the other end's meridian.
        if (a.lat.abs() == 90.0 || b.lat.abs() == 90.0) { return; }
        let s = sweep(edges, a, b);
        let model = edges;
        if (model is GeodesicEdgeModel) {
          let r = model.azimuths.inverse(a, b);
          if (s.abs() == 180.0 && (isZero(r.azi1) || r.azi1.abs() == 180.0)) {
            // Along the meridians, over a pole.
            addLat(if (r.azi1.abs() < 90.0) { 90.0 } else { -90.0 });
            return;
          }
          addVertices(model.geodesic.ellipsoid.f, a, r.azi1, r.a12);
        }
        if (s >= 0.0) { addSpan(a.lon, b.lon, s); } else { addSpan(b.lon, a.lon, -s); }
      }

A geodesic's highest and lowest points, its vertices, where it runs
east or west, if the edge, `a12` degrees of arc from `a` at azimuth
`azi1`, reaches them. On the auxiliary sphere, with reduced latitudes
β, the geodesic is a great circle, `sin β = cos α₀ sin σ`, σ the arc
from where it crosses the equator going north, so its vertices are at
σ = 90° and 270°, at the reduced latitude whose cosine is `sin α₀ = sin
α₁ cos β₁` (Clairaut's relation).

      private addVertices(f: Float64, a: LatLon, azi1: Float64, a12: Float64): Void {
        let p = sincosd(a.lat);
        let bet = norm2((1.0 - f) * p.s, p.c);
        let alp = sincosd(azi1);
        let salp0 = alp.s * bet.c;
        let calp0 = hypot(alp.c, alp.s * bet.s);
        if (isZero(calp0)) { return; }
        let sig1 = atan2d(bet.s, alp.c * bet.c);
        let top = atan2d(calp0, (1.0 - f) * salp0.abs());
        var toNorth = 90.0 - sig1;
        if (toNorth < 0.0) { toNorth += 360.0; }
        if (toNorth <= a12) { addLat(top); }
        var toSouth = 270.0 - sig1;
        if (toSouth >= 360.0) { toSouth -= 360.0; }
        if (toSouth <= a12) { addLat(-top); }
      }

      public addPath(ps: List<Position>): Void {
        for (let p of ps) { addPosition(p); }
        for (var i = 0; i + 1 < ps.length; i += 1) { addEdgeOf(ps[i].point, ps[i + 1].point); }
      }

      private addEdgeOf(a: LatLon, b: LatLon): Void {
        if (a.lat != b.lat || a.lon != b.lon) { addEdge(a, b); }
      }

A polygon's rings, each closed, and the poles the polygon holds, which
bring every longitude.

      public addRings(rings: List<List<Position>>): Void {
        for (let ring of rings) {
          addPath(ring);
          if (ring.length > 1) { addEdgeOf(ring[ring.length - 1].point, ring[0].point); }
        }
        if (wraps && rings.length > 0) {
          for (let pole of [90.0, -90.0]) {
            if (locateInRings(new LatLon(pole, 0.0), rings, edges) == pointInside) {
              addLat(pole);
              full = true;
            }
          }
        }
      }

      public addGeoJson(g: GeoJson): Void {
        when (g) {
          is Point -> addPosition(g.position);
          is MultiPoint -> for (let p of g.positions) { addPosition(p); }
          is LineString -> addPath(g.positions);
          is MultiLineString -> for (let line of g.lines) { addPath(line); }
          is Polygon -> addRings(g.rings);
          is MultiPolygon -> for (let rings of g.polygons) { addRings(rings); }
          is GeometryCollection -> for (let part of g.geometries) { addGeoJson(part); }
          is Feature -> do {
            let geometry = g.geometry;
            if (geometry != null) { addGeoJson(geometry); }
          }
          is FeatureCollection -> for (let f of g.features) { addGeoJson(f); }
          else -> do {}
        }
      }

## The box

Across the antimeridian, the box is the circle less the widest gap
between the arcs: sorted by start, merged where they meet, and the last
merged with the first when it reaches round to it. A tie goes to the
box that doesn't cross.

      public box(across: Boolean): BoundingBox? {
        if (count == 0) { return null; }
        let lon = longitudes(across);
        if (low <= high) {
          new BoundingBox(new LatLon(south, lon.s), new LatLon(north, lon.c), low, high)
        } else {
          new BoundingBox(new LatLon(south, lon.s), new LatLon(north, lon.c))
        }
      }

West and east, as a pair.

      private longitudes(across: Boolean): SinCos {
        if (full) { return new SinCos(-180.0, 180.0); }
        if (!wraps && !across) { return new SinCos(west, east); }
        let all = arcs.toList();
        if (!across) {
          var w = Infinity;
          var e = -Infinity;
          for (let arc of all) {
            if (arc.end > 180.0) { return new SinCos(-180.0, 180.0); }
            w = w.min(arc.start);
            e = e.max(arc.endLon);
          }
          return new SinCos(w, e);
        }
        let sorted = all.sorted { x: LonArc, y: LonArc =>
          if (x.start < y.start) { -1 } else if (x.start > y.start) { 1 } else { 0 }
        };
        let merged = new ListBuilder<LonArc>();
        for (let arc of sorted) {
          if (merged.length == 0 || arc.start > merged[merged.length - 1].end) {
            merged.add(arc);
          } else if (arc.end > merged[merged.length - 1].end) {
            merged[merged.length - 1] = new LonArc(merged[merged.length - 1].start, arc.end, arc.endLon);
          }
        }
        // The last reaching round to the first takes it in.
        var begin = 0;
        while (merged.length - begin > 1 && merged[merged.length - 1].end >= merged[begin].start + 360.0) {
          let last = merged[merged.length - 1];
          let head = merged[begin];
          if (head.end + 360.0 > last.end) {
            merged[merged.length - 1] = new LonArc(last.start, head.end + 360.0, head.endLon);
          }
          begin += 1;
        }
        let rest = merged.toList().slice(begin, merged.length);
        let m = rest.length;
        if (m == 1 && rest[0].end >= rest[0].start + 360.0) { return new SinCos(-180.0, 180.0); }
        var best = -1.0;
        var bestWest = -180.0;
        var bestEast = 180.0;
        for (var i = 0; i < m; i += 1) {
          let here = rest[i];
          let next = rest[(i + 1) % m];
          let gap = if (i + 1 < m) { next.start - here.end } else { next.start + 360.0 - here.end };
          let crosses = next.start > here.endLon;
          if (gap > best || (gap == best && !crosses && bestWest > bestEast)) {
            best = gap;
            bestWest = next.start;
            bestEast = here.endLon;
          }
        }
        new SinCos(bestWest, bestEast)
      }
    }

## Tests

    let boxOf(text: String, edges: EdgeModel, across: Boolean): BoundingBox {
      geoJsonBounds(parseGeoJson(text) orelse panic(), edges, across) as BoundingBox orelse panic()
    }

    /** South, west, north, east, as text, to compare boxes whole. */
    let sides(b: BoundingBox?): String {
      if (b == null) { return "none"; }
      let parts = [b.south, b.west, b.north, b.east].map { x => x.toString() };
      parts.join(" ") { (s: String): String => s }
    }

    let sidesOf(south: Float64, west: Float64, north: Float64, east: Float64): String {
      [south, west, north, east].map { x => x.toString() }.join(" ") { (s: String): String => s }
    }

    let latLons(pairs: List<List<Float64>>): List<LatLon> { pairs.map { p => new LatLon(p[0], p[1]) } }

    let boundsGeodesic = new GeodesicEdgeModel(wgs84.geodesic());
    let boundsRhumb = new RhumbEdgeModel(wgs84.rhumb());

RFC 7946's own boxes (section 5.2): points in Fiji, either side of the
antimeridian, and the box across it; without crossing, the
complementary box the RFC gives too. And its antimeridian example
(section 3.1.9), cut in two: 20° across it, or every longitude without.

    test("planar boxes: the positions' extremes, or across the antimeridian") {
      let fiji = "{\"type\":\"MultiPoint\",\"coordinates\":[[177.0,-20.0],[-178.0,-16.0]]}";
      assert(sides(boxOf(fiji, planarEdges, true)) == sidesOf(-20.0, 177.0, -16.0, -178.0)) { sides(boxOf(fiji, planarEdges, true)) }
      assert(sides(boxOf(fiji, planarEdges, false)) == sidesOf(-20.0, -178.0, -16.0, 177.0));
      let cut = "{\"type\":\"MultiPolygon\",\"coordinates\":[[[[180.0,40.0],[180.0,50.0],[170.0,50.0],[170.0,40.0],[180.0,40.0]]],[[[-170.0,40.0],[-170.0,50.0],[-180.0,50.0],[-180.0,40.0],[-170.0,40.0]]]]}";
      assert(sides(boxOf(cut, planarEdges, true)) == sidesOf(40.0, 170.0, 50.0, -170.0)) { sides(boxOf(cut, planarEdges, true)) }
      assert(sides(boxOf(cut, planarEdges, false)) == sidesOf(40.0, -180.0, 50.0, 180.0));
      // Longitudes beyond 180: plain numbers, or wrapped across.
      let unrolled = "{\"type\":\"LineString\",\"coordinates\":[[170.0,0.0],[190.0,10.0]]}";
      assert(sides(boxOf(unrolled, planarEdges, false)) == sidesOf(0.0, 170.0, 10.0, 190.0));
      assert(sides(boxOf(unrolled, planarEdges, true)) == sidesOf(0.0, 170.0, 10.0, -170.0));
      // A feature collection, RFC 7946's first example: everything in it.
      let fc = "{\"type\":\"FeatureCollection\",\"features\":[{\"type\":\"Feature\",\"geometry\":{\"type\":\"Point\",\"coordinates\":[102.0,0.5]},\"properties\":null},{\"type\":\"Feature\",\"geometry\":{\"type\":\"LineString\",\"coordinates\":[[102.0,0.0],[103.0,1.0],[104.0,0.0],[105.0,1.0]]},\"properties\":null},{\"type\":\"Feature\",\"geometry\":{\"type\":\"Polygon\",\"coordinates\":[[[100.0,0.0],[101.0,0.0],[101.0,1.0],[100.0,1.0],[100.0,0.0]]]},\"properties\":null}]}";
      for (let across of [false, true]) {
        assert(sides(boxOf(fc, planarEdges, across)) == sidesOf(0.0, 100.0, 1.0, 105.0));
      }
      // A planar band reaching the pole.
      let band = "{\"type\":\"Polygon\",\"coordinates\":[[[-180.0,80.0],[180.0,80.0],[180.0,90.0],[-180.0,90.0],[-180.0,80.0]]]}";
      for (let across of [false, true]) {
        assert(sides(boxOf(band, planarEdges, across)) == sidesOf(80.0, -180.0, 90.0, 180.0));
      }
    }

    test("nothing to bound, altitudes, and boxes back into GeoJSON") {
      let empty: List<GeoJson> = [
        new LineString([]), new Feature(null, null), new FeatureCollection([]), new GeometryCollection([]),
        new Polygon([]), new MultiPolygon([]),
      ];
      for (let g of empty) {
        assert(geoJsonBounds(g, planarEdges) == null);
        assert(geoJsonBounds(g, boundsGeodesic, true) == null);
      }
      assert(pathBounds([], boundsRhumb, true) == null);
      let line = parseGeoJson("{\"type\":\"LineString\",\"coordinates\":[[1,2,3],[4,5],[0,1,-7.5]]}") orelse panic();
      let b = geoJsonBounds(line, planarEdges) as BoundingBox orelse panic();
      assert(sides(b) == sidesOf(1.0, 0.0, 5.0, 4.0));
      assert((b.minAltitude ?? NaN) == -7.5 && (b.maxAltitude ?? NaN) == 3.0);
      let flat = geoJsonBounds(parseGeoJson("{\"type\":\"Point\",\"coordinates\":[1,2]}") orelse panic(), planarEdges) as BoundingBox orelse panic();
      assert(flat.minAltitude == null && flat.maxAltitude == null);
      // A box computed goes in the object, and formats.
      let ring = [[0.0, 0.0], [0.0, 90.0], [60.0, 90.0], [60.0, 0.0], [0.0, 0.0]].map { p => new Position(new LatLon(p[0], p[1])) };
      let polygon = new Polygon([ring]);
      let boxed = new Feature(new Polygon([ring], geoJsonBounds(polygon, planarEdges)), null);
      assert((formatGeoJson(boxed) orelse panic()) == "{\"type\":\"Feature\",\"geometry\":{\"type\":\"Polygon\",\"bbox\":[0.0,0.0,90.0,60.0],\"coordinates\":[[[0.0,0.0],[90.0,0.0],[90.0,60.0],[0.0,60.0],[0.0,0.0]]]},\"properties\":null}");
    }

The quadrant from point in polygon's tests: its top edge, from (60, 90)
to (60, 0), is the parallel as a rhumb line, but bulges to 67.8°N as a
geodesic. Every waypoint along it is inside the box, and the highest
within a few meters of its top.

    test("geodesic boxes: edges bulge poleward") {
      let q = latLons([[0.0, 0.0], [0.0, 90.0], [60.0, 90.0], [60.0, 0.0]]);
      let g = pathBounds(q, boundsGeodesic, true) as BoundingBox orelse panic();
      assert(g.south == 0.0 && g.west == 0.0 && g.east == 90.0);
      assert(g.north > 67.75 && g.north < 67.85) { g.north.toString() }
      var highest = -90.0;
      for (let p of wgs84.geodesic().waypoints(q[2], q[3], 2001)) {
        assert(p.lat <= g.north + 1.0e-12) { p.lat.toString() }
        highest = highest.max(p.lat);
      }
      assert(g.north - highest < 1.0e-6) { (g.north - highest).toString() }
      assert(sides(pathBounds(q, boundsRhumb, true)) == sidesOf(0.0, 0.0, 60.0, 90.0));
      assert(sides(pathBounds(q, planarEdges, true)) == sidesOf(0.0, 0.0, 60.0, 90.0));
      // In the south, southward; as a line, the same edges.
      let s = pathBounds(latLons([[-60.0, 0.0], [-60.0, 90.0]]), boundsGeodesic, false) as BoundingBox orelse panic();
      assert(s.north == -60.0 && s.south < -67.75 && s.south > -67.85) { sides(s) }
      // Along the equator, and along a meridian: no bulge.
      assert(sides(pathBounds(latLons([[0.0, 10.0], [0.0, 50.0]]), boundsGeodesic, false)) == sidesOf(0.0, 10.0, 0.0, 50.0));
      assert(sides(pathBounds(latLons([[-10.0, 5.0], [30.0, 5.0]]), boundsGeodesic, false)) == sidesOf(-10.0, 5.0, 30.0, 5.0));
      // Over the pole: (60, 0) to (60, 180) runs along the meridians.
      let over = pathBounds(latLons([[60.0, 0.0], [60.0, 180.0]]), boundsGeodesic, false) as BoundingBox orelse panic();
      assert(over.north == 90.0 && over.south == 60.0) { sides(over) }
      // Across the antimeridian, the short way.
      let across = pathBounds(latLons([[10.0, 170.0], [20.0, -170.0]]), boundsGeodesic, false, true) as BoundingBox orelse panic();
      assert(across.west == 170.0 && across.east == -170.0 && across.south == 10.0 && across.north == 20.0) { sides(across) }
      assert(sides(pathBounds(latLons([[10.0, 170.0], [20.0, -170.0]]), boundsGeodesic, false)) == sidesOf(10.0, -180.0, 20.0, 180.0));
    }

A rhumb line's latitude is monotonic: along any of these, waypoints
never pass their ends' latitudes, so the ends bound it.

    test("rhumb boxes: the ends suffice") {
      let rhumb = wgs84.rhumb();
      let edges = [
        [[0.0, 0.0], [60.0, 90.0]], [[60.0, 90.0], [-30.0, -100.0]], [[-80.0, 10.0], [-80.5, 170.0]],
        [[45.0, 170.0], [45.0, -170.0]], [[89.0, 0.0], [-89.0, 1.0]],
      ];
      for (let e of edges) {
        let a = new LatLon(e[0][0], e[0][1]);
        let b = new LatLon(e[1][0], e[1][1]);
        let lo = a.lat.min(b.lat);
        let hi = a.lat.max(b.lat);
        var previous = a.lat;
        let rising = b.lat >= a.lat;
        for (let p of rhumb.waypoints(a, b, 501)) {
          assert(p.lat >= lo - 1.0e-12 && p.lat <= hi + 1.0e-12) { p.lat.toString() }
          assert(if (rising) { p.lat >= previous - 1.0e-12 } else { p.lat <= previous + 1.0e-12 });
          previous = p.lat;
        }
        let r = pathBounds([a, b], boundsRhumb, false, true) as BoundingBox orelse panic();
        assert(r.south == lo && r.north == hi) { sides(r) }
      }
    }

Rings around a pole hold it, as RFC 7946 section 5.3 writes, by the
right-hand rule: east around the north pole, west around the south.
A ring through a pole reaches it, a slice of the cap (RFC 7946's
`[westlon, minlat, eastlon, 90]`), and a hole at the pole keeps it out.

    test("boxes around the poles") {
      let east = latLons([[80.0, 0.0], [80.0, 90.0], [80.0, 180.0], [80.0, -90.0]]);
      let west = latLons([[80.0, 0.0], [80.0, -90.0], [80.0, 180.0], [80.0, 90.0]]);
      let wedge = latLons([[90.0, 0.0], [70.0, 0.0], [70.0, 90.0]]);
      for (let e of [boundsGeodesic, boundsRhumb]) {
        for (let across of [false, true]) {
          assert(sides(pathBounds(east, e, true, across)) == sidesOf(80.0, -180.0, 90.0, 180.0));
          let w = pathBounds(west, e, true, across) as BoundingBox orelse panic();
          assert(w.south == -90.0 && w.west == -180.0 && w.east == 180.0 && w.north >= 80.0) { sides(w) }
          let s = pathBounds(wedge, e, true, across) as BoundingBox orelse panic();
          assert(s.south == 70.0 && s.west == 0.0 && s.north == 90.0 && s.east == 90.0) { sides(s) }
        }
        // The same ring as a line doesn't hold the pole.
        let line = pathBounds(east, e, false, true) as BoundingBox orelse panic();
        assert(line.north < 90.0 && line.south == 80.0) { sides(line) }
      }
      // Rhumb lines run along the parallels.
      assert(sides(pathBounds(west, boundsRhumb, true)) == sidesOf(-90.0, -180.0, 80.0, 180.0));
      // A cap with a hole at the pole: exterior east, hole west.
      let ringOf = fn (pairs: List<List<Float64>>): List<Position> {
        let out = pairs.map { p => new Position(new LatLon(p[0], p[1])) }.toListBuilder();
        out.add(out[0]);
        out.toList()
      };
      let cap = new Polygon([
        ringOf([[60.0, 0.0], [60.0, 120.0], [60.0, -120.0]]), ringOf([[85.0, 0.0], [85.0, -120.0], [85.0, 120.0]]),
      ]);
      assert(sides(geoJsonBounds(cap, boundsRhumb)) == sidesOf(60.0, -180.0, 85.0, 180.0));
      let g = geoJsonBounds(cap, boundsGeodesic) as BoundingBox orelse panic();
      assert(g.south == 60.0 && g.north > 85.0 && g.north < 90.0) { sides(g) }
      // Around the pole at 89°N, as README's polygon: a cap, or as a
      // line, its edges' bulges, 270° of longitude.
      let near = latLons([[89.0, 0.0], [89.0, 90.0], [89.0, 180.0], [89.0, 270.0]]);
      assert(sides(pathBounds(near, boundsGeodesic, true)) == sidesOf(89.0, -180.0, 90.0, 180.0));
      let open = pathBounds(near, boundsGeodesic, false, true) as BoundingBox orelse panic();
      assert(open.west == 0.0 && open.east == -90.0 && open.north > 89.0 && open.north < 90.0) { sides(open) }
    }

Cases from scripts/antimeridian.py (antimeridian-cases.temper.md): planar
boxes exactly, and geodesic and rhumb ones on a sphere, by vector
algebra and from first principles, the geodesic latitudes within
10⁻⁹°.

    test("generated boxes") {
      let sphere = Ellipsoid.sphere(6371008.8) orelse panic();
      let failures = new ListBuilder<String>();
      var count = 0;
      for (let line of antimeridianCaseText.split("\n")) {
        let v = line.split(" ");
        if (v[0] != "box") { continue; }
        let edges: EdgeModel = when (v[1]) {
          "planar" -> planarEdges;
          "geodesic" -> new GeodesicEdgeModel(sphere.geodesic());
          else -> new RhumbEdgeModel(sphere.rhumb());
        };
        let n = v.map { x => x.toFloat64() orelse NaN };
        let points = new ListBuilder<LatLon>();
        for (var i = 8; i + 1 < n.length; i += 2) { points.add(new LatLon(n[i], n[i + 1])); }
        let got = pathBounds(points.toList(), edges, v[2] == "ring", v[3] == "across");
        count += 1;
        let tol = if (v[1] == "geodesic") { 1.0e-9 } else { 0.0 };
        let ok = got != null && (got.south - n[4]).abs() <= tol && got.west == n[5] &&
          (got.north - n[6]).abs() <= tol && got.east == n[7];
        if (!ok) {
          failures.add("${v.slice(0, 8).join(" ") { (s: String): String => s }}: ${sides(got)}");
        }
      }
      assert(count > 100) { count.toString() }
      let shown = failures.toList().slice(0, failures.length.min(5)).join("; ") { (s: String): String => s };
      assert(failures.length == 0) { "${failures.length.toString()} failures: ${shown}" }
    }
