# Cutting at the antimeridian

RFC 7946 (section 3.1.9) asks for shapes that cross the antimeridian
to be cut in two there, so that no edge crosses it: a line from 170°E
to 170°W becomes two, from 170°E to 180° and from -180° to 170°W, and
a polygon becomes a multipolygon. `cutGeoJsonAtAntimeridian` does that
for any GeoJSON object, by a named edge model, which says where each
edge crosses:

- `planarEdges`: straight in longitude and latitude, as GeoJSON's
  edges are. An edge more than 180° long in longitude is read the
  short way, across the antimeridian, since that's what GeoJSON
  written without cutting means by it (RFC 7946's example).
  Longitudes beyond ±180 (`[190, 45]`) are read as given, and
  unrolled shapes are cut the same as wrapped ones.
- `GeodesicEdgeModel` and `RhumbEdgeModel`: the short way, as point
  in polygon takes them, crossing where the geodesic or rhumb line
  does (a geodesic bulges poleward, so it crosses north of a straight
  line in the north), found on the edge itself: the pieces trace the
  same paths, and hold the same points, as the whole.

For every edge model, an edge from -180 to 180 or back runs from one
side of the antimeridian to the other, as a planar band around a pole
or a cut ring's edge along the pole does, and is already cut, so what's
cut stays cut.

What comes out has every longitude in [-180, 180], and points on the
antimeridian at 180 on the eastern side's pieces and -180 on the
western side's. Lines become multilines, and polygons multipolygons,
when cut in two or more; shapes that don't cross stay as they are
(but for longitudes beyond ±180, brought into range), and so do
points, foreign members, properties, and `bbox` members. A vertex on
the antimeridian is a crossing only if the shape goes on to the other
side.

Polygons' holes stay holes: one that doesn't cross goes with the piece
around it, and one that does is cut with its exterior ring, so the
pieces go round it. A ring around a pole, which crosses the
antimeridian an odd number of times, is closed along the antimeridian
to the pole and along the pole itself, as GeoJSON's planar form needs
(`[180, 80], [180, 90], [-180, 90], [-180, 80]`), around the pole on
its left by the right-hand rule: the north pole for an exterior ring
going east, the south pole for one going west, and the other way for
holes. A ring going around a pole more than once can't be cut, and
throws an `InvalidGeoJson`, as does anything `formatGeoJson` would
refuse.

The pieces of a cut polygon wind by the right-hand rule, exterior
rings counterclockwise, whichever way the polygon wound. Their
altitudes, where the crossing is between two positions with altitudes,
are interpolated along the edge's longitude; corners at the poles take
the altitude before them.

    export let cutGeoJsonAtAntimeridian(g: GeoJson, edges: EdgeModel): GeoJson throws GeodessaError {
      try checkGeoJson(g, "$");
      try cutObject(g, edges, "$")
    }

    let cutObject(g: GeoJson, edges: EdgeModel, path: String): GeoJson throws GeodessaError {
      let at = member(path, "coordinates");
      when (g) {
        is Point -> new Point(inRange(g.position), g.bbox, g.foreignMembers);
        is MultiPoint -> new MultiPoint(g.positions.map { p => inRange(p) }, g.bbox, g.foreignMembers);
        is LineString -> do {
          let pieces = cutLine(g.positions, edges);
          if (pieces.length == 1) {
            new LineString(pieces[0], g.bbox, g.foreignMembers)
          } else if (pieces.length == 0) {
            g
          } else {
            new MultiLineString(pieces, g.bbox, g.foreignMembers)
          }
        }
        is MultiLineString -> do {
          let out = new ListBuilder<List<Position>>();
          for (let line of g.lines) {
            for (let piece of cutLine(line, edges)) { out.add(piece); }
          }
          new MultiLineString(out.toList(), g.bbox, g.foreignMembers)
        }
        is Polygon -> do {
          let pieces = try cutRings(g.rings, edges, at);
          if (pieces.length == 1) {
            new Polygon(pieces[0], g.bbox, g.foreignMembers)
          } else {
            new MultiPolygon(pieces, g.bbox, g.foreignMembers)
          }
        }
        is MultiPolygon -> do {
          let out = new ListBuilder<List<List<Position>>>();
          for (var i = 0; i < g.polygons.length; i += 1) {
            for (let piece of try cutRings(g.polygons[i], edges, element(at, i))) { out.add(piece); }
          }
          new MultiPolygon(out.toList(), g.bbox, g.foreignMembers)
        }
        is GeometryCollection -> do {
          let out = new ListBuilder<Geometry>();
          for (var i = 0; i < g.geometries.length; i += 1) {
            let part = try cutObject(g.geometries[i], edges, element(member(path, "geometries"), i));
            out.add(part as Geometry orelse panic());
          }
          new GeometryCollection(out.toList(), g.bbox, g.foreignMembers)
        }
        is Feature -> do {
          let geometry = g.geometry;
          var cut: Geometry? = null;
          if (geometry != null) {
            let part = try cutObject(geometry, edges, member(path, "geometry"));
            cut = part as Geometry orelse panic();
          }
          new Feature(cut, g.properties, g.id, g.bbox, g.foreignMembers)
        }
        is FeatureCollection -> do {
          let out = new ListBuilder<Feature>();
          for (var i = 0; i < g.features.length; i += 1) {
            let part = try cutObject(g.features[i], edges, element(member(path, "features"), i));
            out.add(part as Feature orelse panic());
          }
          new FeatureCollection(out.toList(), g.bbox, g.foreignMembers)
        }
        else -> g;
      }
    }

    let inRange(p: Position): Position {
      if (p.lon.abs() <= 180.0) { p } else { new Position(new LatLon(p.lat, angNormalize(p.lon)), p.altitude) }
    }

## Unrolling

Each position's longitude is unrolled along the shape, each edge going
the short way, as `λ + 360 w`: λ in (-180, 180], exact, and `w` a
count of turns, so a position on the antimeridian has λ 180, and the
strips between antimeridians are numbered by `w`. The strip a position
is in decides which piece it goes in, and each piece is brought back
into [-180, 180] by its strip.

    class Unrolled(public lams: List<Float64>, public wraps: List<Int>, public sweeps: List<Float64>) {
      public x(i: Int): Float64 { lams[i] + 360.0 * wraps[i].toFloat64() }
    }

    let unroll(ps: List<Position>, edges: EdgeModel): Unrolled {
      let lams = new ListBuilder<Float64>();
      let wraps = new ListBuilder<Int>();
      let sweeps = new ListBuilder<Float64>();
      for (var i = 0; i < ps.length; i += 1) {
        let lam = eastLon(ps[i].lon);
        let w = if (i == 0) {
          roundToInt((ps[0].lon - lam) / 360.0)
        } else {
          let s = cutSweep(edges, ps[i - 1].point, ps[i].point);
          sweeps.add(s);
          roundToInt((lams[i - 1] + 360.0 * wraps[i - 1].toFloat64() + s - lam) / 360.0)
        };
        lams.add(lam);
        wraps.add(w);
      }
      new Unrolled(lams.toList(), wraps.toList(), sweeps.toList())
    }

    let roundToInt(x: Float64): Int { (x + 0.5).floor().toInt32Unsafe() }

How far east an edge goes: as point in polygon has it for geodesic and
rhumb edges, and for planar ones plainly, or the short way when that's
more than 180°. An edge from -180 to 180 or back, from one side of the
antimeridian to the other, is already cut, for every edge model, so
what's cut stays cut.

    let cutSweep(edges: EdgeModel, a: LatLon, b: LatLon): Float64 {
      if (a.lon.abs() == 180.0 && b.lon == -a.lon) { return b.lon - a.lon; }
      if (!(edges is PlanarEdgeModel)) { return sweep(edges, a, b); }
      let d = b.lon - a.lon;
      if (d.abs() <= 180.0) { d } else { angDiff(a.lon, b.lon).s }
    }

Whether the shape is as it should be already: every longitude as
given, in [-180, 180], so it never leaves the strip there.

    let asGiven(ps: List<Position>, u: Unrolled): Boolean {
      for (var i = 0; i < ps.length; i += 1) {
        let lon = ps[i].lon;
        if (lon.abs() > 180.0 || u.x(i) != lon) { return false; }
      }
      true
    }

### Crossings

Where the edge from `ps[i]` crosses the antimeridian at the line
between strips `k` and `k + 1`, as a crossing whose `lon` is unused.
At a vertex on the line, the vertex itself.

    class Crossing(public edge: Int, public line: Int, public east: Boolean, public position: Position) {}

    let crossingsOf(ps: List<Position>, u: Unrolled, edges: EdgeModel, count: Int): List<Crossing> {
      let out = new ListBuilder<Crossing>();
      for (var i = 0; i < count; i += 1) {
        let wa = u.wraps[i];
        let wb = u.wraps[i + 1];
        if (wa == wb) { continue; }
        let east = wb > wa;
        var k = if (east) { wa } else { wa - 1 };
        while (if (east) { k < wb } else { k >= wb }) {
          out.add(new Crossing(i, k, east, crossingAt(ps, u, edges, i, k)));
          k = if (east) { k + 1 } else { k - 1 };
        }
      }
      out.toList()
    }

    let crossingAt(ps: List<Position>, u: Unrolled, edges: EdgeModel, i: Int, k: Int): Position {
      let a = ps[i];
      let b = ps[i + 1];
      if (u.lams[i] == 180.0 && u.wraps[i] == k) { return a; }
      if (u.lams[i + 1] == 180.0 && u.wraps[i + 1] == k) { return b; }
      let s = u.sweeps[i];
      let dx = 180.0 + 360.0 * k.toFloat64() - u.x(i);
      let t = dx / s;
      let lat = if (a.lat == b.lat && !(edges is GeodesicEdgeModel)) {
        a.lat
      } else {
        when (edges) {
          is GeodesicEdgeModel -> geodesicCrossing(edges, a.point, b.point, dx, s);
          is RhumbEdgeModel -> do {
            if (a.lat.abs() == 90.0) {
              a.lat
            } else if (b.lat.abs() == 90.0) {
              b.lat
            } else {
              let r = edges.rhumb;
              let psiA = r.isometricLatitude(a.lat);
              r.latitudeFromIsometric(psiA + (r.isometricLatitude(b.lat) - psiA) * t)
            }
          }
          else -> a.lat + (b.lat - a.lat) * t;
        }
      };
      let x = a.altitude;
      let y = b.altitude;
      let altitude: Float64? = if (x != null && y != null) { x + (y - x) * t } else { null };
      new Position(new LatLon(lat, 180.0), altitude)
    }

Where a geodesic crosses a meridian, `dx` east of its start (`s` the
edge's whole sweep): by Newton's method on the distance along it, the
longitude's derivative being `sin α / r`, `r` the parallel's radius,
kept within the bracket, and bisected when a step would leave it. A
geodesic along the meridians crosses at the pole it goes over, and
one from a pole is at the pole until it leaves along the other end's
meridian.

    let geodesicCrossing(edges: GeodesicEdgeModel, a: LatLon, b: LatLon, dx: Float64, s: Float64): Float64 {
      if (a.lat.abs() == 90.0) { return a.lat; }
      if (b.lat.abs() == 90.0) { return b.lat; }
      let geod = edges.geodesic;
      let line = geod.inverseLine(a, b);
      if (s.abs() == 180.0 && (isZero(line.azi1) || line.azi1.abs() == 180.0)) {
        return if (line.azi1.abs() < 90.0) { 90.0 } else { -90.0 };
      }
      let ell = geod.ellipsoid;
      var lo = 0.0;
      var hi = line.distance;
      var d = hi * (dx / s);
      var lat = a.lat;
      for (var i = 0; i < 100; i += 1) {
        let r = line.unrolledPosition(d);
        lat = r.point2.lat;
        let f = r.point2.lon - a.lon - dx;
        let ahead = if (s > 0.0) { f } else { -f };
        if (isZero(ahead)) { break; }
        if (ahead > 0.0) { hi = d; } else { lo = d; }
        let p = sincosd(lat);
        let radius = ell.a * p.c / (1.0 - ell.e2 * p.s * p.s).sqrt();
        let rate = toDegrees(sincosd(r.azi2).s / radius);
        var next = d - f / rate;
        if (!(next > lo && next < hi)) { next = (lo + hi) / 2.0; }
        if ((next - d).abs() <= 1.0e-9 || hi - lo <= 1.0e-9) {
          lat = line.unrolledPosition(next).point2.lat;
          break;
        }
        d = next;
      }
      lat
    }

## Lines

A line in pieces, a new one at each crossing, each brought into range
by its strip; pieces with one position, a line only touching the
antimeridian, are dropped.

    let cutLine(ps: List<Position>, edges: EdgeModel): List<List<Position>> {
      if (ps.length < 2) { return [ps.map { p => inRange(p) }]; }
      let u = unroll(ps, edges);
      if (asGiven(ps, u)) { return [ps]; }
      let crossings = crossingsOf(ps, u, edges, ps.length - 1);
      let out = new ListBuilder<List<Position>>();
      var piece = new ListBuilder<Position>();
      var strip = u.wraps[0];
      piece.add(shifted(ps[0], u, 0, strip, 0));
      var j = 0;
      for (var i = 0; i + 1 < ps.length; i += 1) {
        while (j < crossings.length && crossings[j].edge == i) {
          let c = crossings[j];
          piece.add(onLine(c.position, c.east));
          addPiece(out, piece.toList());
          piece = new ListBuilder<Position>();
          strip = if (c.east) { c.line + 1 } else { c.line };
          piece.add(onLine(c.position, !c.east));
          j += 1;
        }
        piece.add(shifted(ps[i + 1], u, i + 1, strip, 0));
      }
      addPiece(out, piece.toList());
      out.toList()
    }

    let addPiece(out: ListBuilder<List<Position>>, piece: List<Position>): Void {
      let line = deduplicated(piece);
      if (line.length >= 2) { out.add(line); }
    }

A position in strip `strip`'s terms, its turns offset by `turns`.

    let shifted(p: Position, u: Unrolled, i: Int, strip: Int, turns: Int): Position {
      let lon = u.lams[i] + 360.0 * (u.wraps[i] + turns - strip).toFloat64();
      if (lon == p.lon) { p } else { new Position(new LatLon(p.lat, lon), p.altitude) }
    }

A crossing on its strip's east side (180) or west side (-180).

    let onLine(p: Position, eastSide: Boolean): Position {
      new Position(new LatLon(p.lat, if (eastSide) { 180.0 } else { -180.0 }), p.altitude)
    }

    let deduplicated(ps: List<Position>): List<Position> {
      let out = new ListBuilder<Position>();
      for (let p of ps) {
        if (out.length == 0 || out[out.length - 1].lat != p.lat || out[out.length - 1].lon != p.lon) { out.add(p); }
      }
      out.toList()
    }

## Polygons

A polygon's rings that cross are cut into arcs, each between two
crossings, in one strip, brought into [-180, 180]. The pieces are then
traced around: each arc, from where it leaves the strip, goes along
the strip's edge to the next arc's start, counterclockwise round the
box from -180 to 180 and from -90 to 90 (north along 180, west along
the north pole, south along -180, east along the south pole), which
keeps the polygon on the left, as every ring is first wound: exterior
rings counterclockwise and holes clockwise, but for rings around a
pole, which already are, by the right-hand rule. Holes that don't cross
go in the piece around them.

    class CutArc(public points: List<Position>) {
      public get entry(): Position { points[0] }
      public get exit(): Position { points[points.length - 1] }
    }

    let cutRings(rings: List<List<Position>>, edges: EdgeModel, path: String): List<List<List<Position>>> throws GeodessaError {
      if (rings.length == 0) { return [rings]; }
      let arcs = new ListBuilder<CutArc>();
      let whole = new ListBuilder<List<Position>>();
      var anyCut = false;
      var allGiven = true;
      for (var r = 0; r < rings.length; r += 1) {
        var ring = rings[r];
        var u = unroll(ring, edges);
        let n = ring.length;
        let turns = u.wraps[n - 1] - u.wraps[0];
        if (turns > 1 || turns < -1) {
          throw new InvalidGeoJson("a ring that goes around a pole more than once can't be cut", element(path, r));
        }
        if (asGiven(ring, u)) {
          whole.add(ring);
          continue;
        }
        allGiven = false;
        // In one strip, a vertex on the antimeridian aside: uncut.
        var lowStrip = 0;
        var oneStrip = turns == 0;
        if (oneStrip) {
          let strips = new ListBuilder<Int>();
          for (var i = 0; i < n; i += 1) {
            if (u.lams[i] != 180.0) { strips.add(u.wraps[i]); }
          }
          if (strips.length > 0) {
            lowStrip = strips[0];
            for (let w of strips.toList()) { if (w != lowStrip) { oneStrip = false; } }
          }
          for (var i = 0; i < n; i += 1) {
            if (u.lams[i] == 180.0 && u.wraps[i] != lowStrip && u.wraps[i] != lowStrip - 1) { oneStrip = false; }
          }
        }
        if (oneStrip) {
          let out = new ListBuilder<Position>();
          for (var i = 0; i < n; i += 1) {
            out.add(if (u.lams[i] == 180.0 && u.wraps[i] == lowStrip - 1) {
              onLine(ring[i], false)
            } else {
              shifted(ring[i], u, i, lowStrip, 0)
            });
          }
          whole.add(out.toList());
          continue;
        }
        if (r == 0) { anyCut = true; }
        // Exterior rings counterclockwise, holes clockwise.
        if (turns == 0) {
          let area = unrolledArea(ring, u);
          if ((r == 0 && area < 0.0) || (r > 0 && area > 0.0)) {
            let reversed = ring.toListBuilder();
            reversed.reverse();
            ring = reversed.toList();
            u = unroll(ring, edges);
          }
        }
        addArcs(arcs, ring, u, edges, turns);
      }
      if (allGiven) { return [rings]; }
      if (!anyCut) {
        if (arcs.length > 0) {
          throw new InvalidGeoJson("a hole crosses the antimeridian where its exterior ring doesn't", path);
        }
        return [whole.toList()];
      }
      let pieces = try traced(arcs.toList(), path);
      if (pieces.length == 0) { return []; }
      // Holes that don't cross, in the piece around them.
      let holes = new ListBuilder<ListBuilder<List<Position>>>();
      for (var k = 0; k < pieces.length; k += 1) { holes.add(new ListBuilder<List<Position>>()); }
      for (let hole of whole.toList()) {
        var home = 0;
        for (var k = 0; k < pieces.length; k += 1) {
          var where = pointOnBoundary;
          for (let p of hole) {
            where = locateInRings(p.point, [pieces[k]], planarEdges);
            if (where != pointOnBoundary) { break; }
          }
          if (where == pointInside) {
            home = k;
            break;
          }
        }
        holes[home].add(hole);
      }
      let out = new ListBuilder<List<List<Position>>>();
      for (var k = 0; k < pieces.length; k += 1) {
        let polygon = new ListBuilder<List<Position>>();
        polygon.add(pieces[k]);
        for (let hole of holes[k].toList()) { polygon.add(hole); }
        out.add(polygon.toList());
      }
      out.toList()
    }

Twice a ring's signed area in unrolled longitude and latitude.

    let unrolledArea(ring: List<Position>, u: Unrolled): Float64 {
      let x0 = u.x(0);
      let y0 = ring[0].lat;
      var sum = 0.0;
      for (var i = 1; i + 1 < ring.length; i += 1) {
        sum += (u.x(i) - x0) * (ring[i + 1].lat - y0) - (u.x(i + 1) - x0) * (ring[i].lat - y0);
      }
      sum
    }

A closed ring's arcs, one from each crossing to the next, the last
going round past the ring's end to the first, `turns` later.

    let addArcs(arcs: ListBuilder<CutArc>, ring: List<Position>, u: Unrolled, edges: EdgeModel, turns: Int): Void {
      let n = ring.length;
      let crossings = crossingsOf(ring, u, edges, n - 1);
      let m = crossings.length;
      for (var j = 0; j < m; j += 1) {
        let c = crossings[j];
        let last = j + 1 == m;
        let d = crossings[if (last) { 0 } else { j + 1 }];
        let strip = if (c.east) { c.line + 1 } else { c.line };
        let points = new ListBuilder<Position>();
        points.add(onLine(c.position, !c.east));
        if (last) {
          for (var i = c.edge + 1; i < n; i += 1) { points.add(shifted(ring[i], u, i, strip, 0)); }
          for (var i = 1; i <= d.edge; i += 1) { points.add(shifted(ring[i], u, i, strip, turns)); }
        } else {
          for (var i = c.edge + 1; i <= d.edge; i += 1) { points.add(shifted(ring[i], u, i, strip, 0)); }
        }
        points.add(onLine(d.position, d.east));
        arcs.add(new CutArc(deduplicated(points.toList())));
      }
    }

Around the box, counterclockwise from its south-east corner: how far
along a point on its east or west side is, and its corners.

    let around(p: Position): Float64 { if (p.lon > 0.0) { p.lat + 90.0 } else { 630.0 - p.lat } }

    let corners: List<LatLon> = [
      new LatLon(-90.0, 180.0), new LatLon(90.0, 180.0), new LatLon(90.0, -180.0), new LatLon(-90.0, -180.0),
    ];
    let cornersAround: List<Float64> = [0.0, 180.0, 540.0, 720.0];

    let traced(arcs: List<CutArc>, path: String): List<List<Position>> throws GeodessaError {
      let used = new ListBuilder<Boolean>();
      for (var k = 0; k < arcs.length; k += 1) { used.add(false); }
      let out = new ListBuilder<List<Position>>();
      for (var first = 0; first < arcs.length; first += 1) {
        if (used[first]) { continue; }
        let ring = new ListBuilder<Position>();
        var a = first;
        while (true) {
          used[a] = true;
          for (let p of arcs[a].points) { ring.add(p); }
          let exit = arcs[a].exit;
          let from = around(exit);
          // The next start along, the first arc winning ties.
          var next = -1;
          var best = Infinity;
          for (var b = 0; b < arcs.length; b += 1) {
            var d = around(arcs[b].entry) - from;
            if (d < 0.0) { d += 1080.0; }
            if (d < best || (d == best && b == first)) {
              best = d;
              next = b;
            }
          }
          for (var k = 0; k < 4; k += 1) {
            // Corners in order, from the one after `from`.
            let c = (k + cornerAfter(from)) % 4;
            var dc = cornersAround[c] - from;
            if (dc < 0.0) { dc += 1080.0; }
            if (dc > 0.0 && dc < best) { ring.add(new Position(corners[c], exit.altitude)); }
          }
          if (next == first) { break; }
          if (used[next]) {
            throw new InvalidGeoJson("rings cross each other at the antimeridian", path);
          }
          a = next;
        }
        ring.add(ring[0]);
        let closed = deduplicated(ring.toList());
        if (closed.length >= 4 && planarAreaSign(closed) != 0) { out.add(closed); }
      }
      out.toList()
    }

    let cornerAfter(t: Float64): Int {
      if (t < 180.0) { 1 } else if (t < 540.0) { 2 } else if (t < 720.0) { 3 } else { 0 }
    }

## Tests

    let cutText(text: String, edges: EdgeModel): String {
      formatGeoJson(cutGeoJsonAtAntimeridian(parseGeoJson(text) orelse panic(), edges) orelse panic()) orelse panic()
    }

    let cutProblem(text: String, edges: EdgeModel): String {
      do {
        cutGeoJsonAtAntimeridian(parseGeoJson(text) orelse panic(), edges);
        "ok"
      } catch (e) {
        when (e) {
          is InvalidGeoJson -> e.toString();
          else -> "other error";
        }
      }
    }

    let cutModels: List<EdgeModel> = [planarEdges, new GeodesicEdgeModel(wgs84.geodesic()), new RhumbEdgeModel(wgs84.rhumb())];

    /** A ring as text, starting at its least position, to compare rings whatever their start. */
    let ringKey(ring: List<Position>): String {
      let n = ring.length - 1;
      var k = 0;
      for (var i = 1; i < n; i += 1) {
        let p = ring[i];
        let q = ring[k];
        if (p.lon < q.lon || (p.lon == q.lon && p.lat < q.lat)) { k = i; }
      }
      let parts = new ListBuilder<String>();
      for (var i = 0; i < n; i += 1) {
        let p = ring[(k + i) % n];
        parts.add("${p.lon.toString()},${p.lat.toString()}");
      }
      parts.toList().join(" ") { (s: String): String => s }
    }

    /** Whether two multipolygons have the same polygons, in any order, their rings starting anywhere. */
    let samePolygons(a: MultiPolygon, b: MultiPolygon): Boolean {
      if (a.polygons.length != b.polygons.length) { return false; }
      let keys = fn (m: MultiPolygon): List<String> {
        m.polygons.map { rings => rings.map { r => ringKey(r) }.join("|") { (s: String): String => s } }
      };
      let theirs = keys(b);
      for (let key of keys(a)) {
        var found = false;
        for (let other of theirs) { if (other == key) { found = true; } }
        if (!found) { return false; }
      }
      true
    }

RFC 7946's example (section 3.1.9): its line and polygon, written
across the antimeridian, give its cut forms, the line exactly, and the
polygon's pieces the same rings, which start elsewhere.

    test("RFC 7946's antimeridian example") {
      let line = "{\"type\":\"LineString\",\"coordinates\":[[170.0,45.0],[-170.0,45.0]]}";
      let rfcLine = "{\"type\":\"MultiLineString\",\"coordinates\":[[[170.0,45.0],[180.0,45.0]],[[-180.0,45.0],[-170.0,45.0]]]}";
      assert(cutText(line, planarEdges) == rfcLine) { cutText(line, planarEdges) }
      assert(cutText(line, new RhumbEdgeModel(wgs84.rhumb())) == rfcLine);
      let polygon = "{\"type\":\"Polygon\",\"coordinates\":[[[170.0,40.0],[-170.0,40.0],[-170.0,50.0],[170.0,50.0],[170.0,40.0]]]}";
      let cut = cutText(polygon, planarEdges);
      assert(cut == "{\"type\":\"MultiPolygon\",\"coordinates\":[[[[-180.0,40.0],[-170.0,40.0],[-170.0,50.0],[-180.0,50.0],[-180.0,40.0]]],[[[180.0,50.0],[170.0,50.0],[170.0,40.0],[180.0,40.0],[180.0,50.0]]]]}") { cut }
      let rfcPolygon = "{\"type\":\"MultiPolygon\",\"coordinates\":[[[[180.0,40.0],[180.0,50.0],[170.0,50.0],[170.0,40.0],[180.0,40.0]]],[[[-170.0,40.0],[-170.0,50.0],[-180.0,50.0],[-180.0,40.0],[-170.0,40.0]]]]}";
      assert(samePolygons(
        (parseGeoJson(cut) orelse panic()) as MultiPolygon orelse panic(),
        (parseGeoJson(rfcPolygon) orelse panic()) as MultiPolygon orelse panic(),
      ));
      // The RFC's cut forms are already cut, for every edge model.
      for (let m of cutModels) {
        assert(cutText(rfcLine, m) == rfcLine);
        assert(cutText(rfcPolygon, m) == rfcPolygon);
      }
    }

    test("both ways, unrolled longitudes, and shapes that don't cross") {
      assert(cutText("{\"type\":\"LineString\",\"coordinates\":[[-170.0,45.0],[170.0,45.0]]}", planarEdges) ==
        "{\"type\":\"MultiLineString\",\"coordinates\":[[[-170.0,45.0],[-180.0,45.0]],[[180.0,45.0],[170.0,45.0]]]}");
      // Unrolled, the same as wrapped.
      assert(cutText("{\"type\":\"LineString\",\"coordinates\":[[170.0,45.0],[190.0,45.0]]}", planarEdges) ==
        "{\"type\":\"MultiLineString\",\"coordinates\":[[[170.0,45.0],[180.0,45.0]],[[-180.0,45.0],[-170.0,45.0]]]}");
      // Beyond 180 but not across: brought into range.
      assert(cutText("{\"type\":\"LineString\",\"coordinates\":[[190.0,10.0],[200.0,20.0]]}", planarEdges) ==
        "{\"type\":\"LineString\",\"coordinates\":[[-170.0,10.0],[-160.0,20.0]]}");
      assert(cutText("{\"type\":\"MultiPoint\",\"coordinates\":[[190.0,10.0],[-180.0,0.0],[180.0,1.0]]}", planarEdges) ==
        "{\"type\":\"MultiPoint\",\"coordinates\":[[-170.0,10.0],[-180.0,0.0],[180.0,1.0]]}");
      // Nothing to cut: the same.
      let calm = [
        "{\"type\":\"Point\",\"coordinates\":[102.0,0.5]}",
        "{\"type\":\"LineString\",\"coordinates\":[[102.0,0.0],[103.0,1.0],[104.0,0.0],[105.0,1.0]]}",
        "{\"type\":\"Polygon\",\"coordinates\":[[[100.0,0.0],[101.0,0.0],[101.0,1.0],[100.0,1.0],[100.0,0.0]],[[100.8,0.8],[100.8,0.2],[100.2,0.2],[100.2,0.8],[100.8,0.8]]]}",
        "{\"type\":\"Polygon\",\"coordinates\":[[[-180.0,80.0],[180.0,80.0],[180.0,90.0],[-180.0,90.0],[-180.0,80.0]]]}",
        "{\"type\":\"LineString\",\"coordinates\":[]}",
      ];
      for (let text of calm) {
        assert(cutText(text, planarEdges) == text) { cutText(text, planarEdges) }
      }
      // Features and collections: cut inside, the rest kept.
      let f = "{\"type\":\"FeatureCollection\",\"features\":[{\"type\":\"Feature\",\"id\":7,\"bbox\":[170.0,45.0,-170.0,45.0],\"geometry\":{\"type\":\"GeometryCollection\",\"geometries\":[{\"type\":\"LineString\",\"coordinates\":[[170.0,45.0],[-170.0,45.0]]}]},\"properties\":{\"name\":\"x\"},\"title\":\"kept\"}]}";
      assert(cutText(f, planarEdges) == "{\"type\":\"FeatureCollection\",\"features\":[{\"type\":\"Feature\",\"id\":7,\"bbox\":[170.0,45.0,-170.0,45.0],\"geometry\":{\"type\":\"GeometryCollection\",\"geometries\":[{\"type\":\"MultiLineString\",\"coordinates\":[[[170.0,45.0],[180.0,45.0]],[[-180.0,45.0],[-170.0,45.0]]]}]},\"properties\":{\"name\":\"x\"},\"title\":\"kept\"}]}") { cutText(f, planarEdges) }
      // Altitudes, interpolated at the crossing.
      assert(cutText("{\"type\":\"LineString\",\"coordinates\":[[170.0,0.0,100.0],[-170.0,10.0,200.0]]}", planarEdges) ==
        "{\"type\":\"MultiLineString\",\"coordinates\":[[[170.0,0.0,100.0],[180.0,5.0,150.0]],[[-180.0,5.0,150.0],[-170.0,10.0,200.0]]]}");
    }

A vertex on the antimeridian is a crossing only when the shape goes on
to the other side.

    test("touching the antimeridian") {
      let touch = "{\"type\":\"LineString\",\"coordinates\":[[170.0,0.0],[180.0,10.0],[170.0,20.0]]}";
      assert(cutText(touch, planarEdges) == touch);
      assert(cutText("{\"type\":\"LineString\",\"coordinates\":[[170.0,0.0],[180.0,10.0],[-170.0,20.0]]}", planarEdges) ==
        "{\"type\":\"MultiLineString\",\"coordinates\":[[[170.0,0.0],[180.0,10.0]],[[-180.0,10.0],[-170.0,20.0]]]}");
      // From -180 going west: the same meridian as 180, on the side
      // the line is.
      assert(cutText("{\"type\":\"LineString\",\"coordinates\":[[-180.0,10.0],[170.0,20.0]]}", planarEdges) ==
        "{\"type\":\"LineString\",\"coordinates\":[[180.0,10.0],[170.0,20.0]]}");
      let corner = "{\"type\":\"Polygon\",\"coordinates\":[[[170.0,0.0],[180.0,5.0],[170.0,10.0],[170.0,0.0]]]}";
      assert(cutText(corner, planarEdges) == corner);
    }

    test("several crossings") {
      assert(cutText("{\"type\":\"LineString\",\"coordinates\":[[170.0,0.0],[-170.0,1.0],[170.0,2.0],[-170.0,3.0]]}", planarEdges) ==
        "{\"type\":\"MultiLineString\",\"coordinates\":[[[170.0,0.0],[180.0,0.5]],[[-180.0,0.5],[-170.0,1.0],[-180.0,1.5]],[[180.0,1.5],[170.0,2.0],[180.0,2.5]],[[-180.0,2.5],[-170.0,3.0]]]}");
      // A C open to the west, its notch cut by the antimeridian: two
      // pieces west of it, one east.
      let c = "{\"type\":\"Polygon\",\"coordinates\":[[[175.0,0.0],[-175.0,0.0],[-175.0,10.0],[175.0,10.0],[175.0,7.0],[-178.0,7.0],[-178.0,3.0],[175.0,3.0],[175.0,0.0]]]}";
      let want = "{\"type\":\"MultiPolygon\",\"coordinates\":[[[[-180.0,0.0],[-175.0,0.0],[-175.0,10.0],[-180.0,10.0],[-180.0,7.0],[-178.0,7.0],[-178.0,3.0],[-180.0,3.0],[-180.0,0.0]]],[[[180.0,10.0],[175.0,10.0],[175.0,7.0],[180.0,7.0],[180.0,10.0]]],[[[180.0,3.0],[175.0,3.0],[175.0,0.0],[180.0,0.0],[180.0,3.0]]]]}";
      assert(cutText(c, planarEdges) == want) { cutText(c, planarEdges) }
      // Wound the other way, the same pieces, by the right-hand rule.
      let reversed = "{\"type\":\"Polygon\",\"coordinates\":[[[175.0,0.0],[175.0,3.0],[-178.0,3.0],[-178.0,7.0],[175.0,7.0],[175.0,10.0],[-175.0,10.0],[-175.0,0.0],[175.0,0.0]]]}";
      assert(samePolygons(
        (parseGeoJson(cutText(reversed, planarEdges)) orelse panic()) as MultiPolygon orelse panic(),
        (parseGeoJson(want) orelse panic()) as MultiPolygon orelse panic(),
      ));
    }

    test("holes") {
      // A hole west of the antimeridian goes with the piece around it.
      let aside = "{\"type\":\"Polygon\",\"coordinates\":[[[170.0,-10.0],[-170.0,-10.0],[-170.0,10.0],[170.0,10.0],[170.0,-10.0]],[[172.0,-2.0],[172.0,2.0],[176.0,2.0],[176.0,-2.0],[172.0,-2.0]]]}";
      assert(cutText(aside, planarEdges) == "{\"type\":\"MultiPolygon\",\"coordinates\":[[[[-180.0,-10.0],[-170.0,-10.0],[-170.0,10.0],[-180.0,10.0],[-180.0,-10.0]]],[[[180.0,10.0],[170.0,10.0],[170.0,-10.0],[180.0,-10.0],[180.0,10.0]],[[172.0,-2.0],[172.0,2.0],[176.0,2.0],[176.0,-2.0],[172.0,-2.0]]]]}") { cutText(aside, planarEdges) }
      // One across it is cut too, the pieces going round it.
      let across = "{\"type\":\"Polygon\",\"coordinates\":[[[170.0,-10.0],[-170.0,-10.0],[-170.0,10.0],[170.0,10.0],[170.0,-10.0]],[[178.0,-5.0],[178.0,5.0],[-178.0,5.0],[-178.0,-5.0],[178.0,-5.0]]]}";
      assert(cutText(across, planarEdges) == "{\"type\":\"MultiPolygon\",\"coordinates\":[[[[-180.0,-10.0],[-170.0,-10.0],[-170.0,10.0],[-180.0,10.0],[-180.0,5.0],[-178.0,5.0],[-178.0,-5.0],[-180.0,-5.0],[-180.0,-10.0]]],[[[180.0,10.0],[170.0,10.0],[170.0,-10.0],[180.0,-10.0],[180.0,-5.0],[178.0,-5.0],[178.0,5.0],[180.0,5.0],[180.0,10.0]]]]}") { cutText(across, planarEdges) }
    }

Rings around a pole, closed through it by the right-hand rule, the
same for every edge model when their crossings are at vertices.

    test("around the poles") {
      let north = "{\"type\":\"Polygon\",\"coordinates\":[[[0.0,80.0],[90.0,80.0],[180.0,80.0],[-90.0,80.0],[0.0,80.0]]]}";
      let south = "{\"type\":\"Polygon\",\"coordinates\":[[[0.0,-80.0],[-90.0,-80.0],[180.0,-80.0],[90.0,-80.0],[0.0,-80.0]]]}";
      let band = "{\"type\":\"Polygon\",\"coordinates\":[[[0.0,60.0],[120.0,60.0],[-120.0,60.0],[0.0,60.0]],[[0.0,85.0],[-120.0,85.0],[120.0,85.0],[0.0,85.0]]]}";
      for (let m of cutModels) {
        assert(cutText(north, m) == "{\"type\":\"Polygon\",\"coordinates\":[[[-180.0,80.0],[-90.0,80.0],[0.0,80.0],[90.0,80.0],[180.0,80.0],[180.0,90.0],[-180.0,90.0],[-180.0,80.0]]]}") { cutText(north, m) }
        assert(cutText(south, m) == "{\"type\":\"Polygon\",\"coordinates\":[[[180.0,-80.0],[90.0,-80.0],[0.0,-80.0],[-90.0,-80.0],[-180.0,-80.0],[-180.0,-90.0],[180.0,-90.0],[180.0,-80.0]]]}") { cutText(south, m) }
      }
      let rhumb = new RhumbEdgeModel(wgs84.rhumb());
      assert(cutText(band, rhumb) == "{\"type\":\"Polygon\",\"coordinates\":[[[-180.0,60.0],[-120.0,60.0],[0.0,60.0],[120.0,60.0],[180.0,60.0],[180.0,85.0],[120.0,85.0],[0.0,85.0],[-120.0,85.0],[-180.0,85.0],[-180.0,60.0]]]}") { cutText(band, rhumb) }
      // Twice around: refused.
      let twice = "{\"type\":\"Polygon\",\"coordinates\":[[[0.0,80.0],[120.0,80.0],[-120.0,80.0],[0.0,80.0],[120.0,80.0],[-120.0,80.0],[0.0,80.0]]]}";
      assert(cutProblem(twice, planarEdges) == "a ring that goes around a pole more than once can't be cut at $['coordinates'][0]") { cutProblem(twice, planarEdges) }
      // Not GeoJSON: refused as formatGeoJson refuses it.
      let open = new Polygon([[new Position(new LatLon(0.0, 0.0)), new Position(new LatLon(0.0, 1.0)), new Position(new LatLon(1.0, 1.0)), new Position(new LatLon(1.0, 0.0))]]);
      let refused = do {
        cutGeoJsonAtAntimeridian(open, planarEdges);
        "ok"
      } catch (e) {
        when (e) {
          is InvalidGeoJson -> e.toString();
          else -> "other error";
        }
      };
      assert(refused == "a linear ring must end where it starts at $['coordinates'][0]") { refused }
    }

Geodesics cross where the geodesic does, north of the straight line in
the north: the crossing is on the geodesic, which is the two pieces'
geodesics put end to end. Rhumb lines along a parallel cross on it.

    test("geodesic and rhumb crossings") {
      let geod = wgs84.geodesic();
      let a = new LatLon(45.0, 170.0);
      let b = new LatLon(45.0, -170.0);
      let cut = cutGeoJsonAtAntimeridian(new LineString([new Position(a), new Position(b)]), new GeodesicEdgeModel(geod)) orelse panic();
      let lines = (cut as MultiLineString orelse panic()).lines;
      assert(lines.length == 2);
      let c = lines[0][1].point;
      assert(c.lon == 180.0 && lines[1][0].lon == -180.0 && lines[1][0].lat == c.lat);
      assert(c.lat > 45.1 && c.lat < 45.5) { c.lat.toString() }
      let whole = geod.inverse(a, b);
      let first = geod.inverse(a, c);
      let second = geod.inverse(c, b);
      assert((first.azi1 - whole.azi1).abs() < 1.0e-9) { (first.azi1 - whole.azi1).toString() }
      assert((first.s12 + second.s12 - whole.s12).abs() < 1.0e-6) { (first.s12 + second.s12 - whole.s12).toString() }
      let rhumb = wgs84.rhumb();
      let r = cutGeoJsonAtAntimeridian(new LineString([new Position(a), new Position(b)]), new RhumbEdgeModel(rhumb)) orelse panic();
      assert((r as MultiLineString orelse panic()).lines[0][1].lat == 45.0);
      // The isometric latitude and back.
      for (let lat of [-89.9, -45.0, 0.0, 30.0, 60.0, 89.0]) {
        let back = rhumb.latitudeFromIsometric(rhumb.isometricLatitude(lat));
        assert((back - lat).abs() < 1.0e-12) { "${lat.toString()}: ${back.toString()}" }
      }
      assert(rhumb.latitudeFromIsometric(Infinity) == 90.0 && rhumb.latitudeFromIsometric(-Infinity) == -90.0);
    }

Cases from scripts/antimeridian.py: crossing latitudes, on a sphere for
geodesics and rhumb lines, within 10⁻⁹°; and rings cut, whose pieces
must hold the points the whole ring holds, by the same edge model,
format and read back the same, have every longitude in [-180, 180],
and not change when cut again; geodesic and rhumb pieces keep the
ring's bounding box.

    test("generated crossings and cuts") {
      let sphere = Ellipsoid.sphere(6371008.8) orelse panic();
      let modelOf = fn (name: String): EdgeModel {
        when (name) {
          "planar" -> planarEdges;
          "geodesic" -> new GeodesicEdgeModel(sphere.geodesic());
          else -> new RhumbEdgeModel(sphere.rhumb());
        }
      };
      let failures = new ListBuilder<String>();
      var crossings = 0;
      var points = 0;
      var pieces: GeoJson = new MultiPolygon([]);
      var edges: EdgeModel = planarEdges;
      var name = "";
      for (let line of antimeridianCaseText.split("\n")) {
        let v = line.split(" ");
        let n = v.map { x => x.toFloat64() orelse NaN };
        if (v[0] == "crossing") {
          crossings += 1;
          let a = new Position(new LatLon(n[2], n[3]));
          let b = new Position(new LatLon(n[4], n[5]));
          let cut = cutGeoJsonAtAntimeridian(new LineString([a, b]), modelOf(v[1])) orelse panic();
          let ok = when (cut) {
            is MultiLineString -> cut.lines.length == 2 && (cut.lines[0][1].lat - n[6]).abs() <= 1.0e-9 &&
              cut.lines[1][0].lat == cut.lines[0][1].lat && cut.lines[0][1].lon == -cut.lines[1][0].lon &&
              cut.lines[0][1].lon.abs() == 180.0;
            else -> false;
          };
          if (!ok) { failures.add("crossing ${v[1]} ${v[2]} ${v[3]}"); }
        } else if (v[0] == "cut") {
          name = "${v[1]} ${v[2]} ${v[3]}";
          edges = modelOf(v[1]);
          let ring = new ListBuilder<Position>();
          for (var i = 2; i + 1 < n.length; i += 2) { ring.add(new Position(new LatLon(n[i], n[i + 1]))); }
          ring.add(ring[0]);
          let whole = new Polygon([ring.toList()]);
          pieces = cutGeoJsonAtAntimeridian(whole, edges) orelse panic();
          let text = formatGeoJson(pieces) orelse panic();
          if ((formatGeoJson(parseGeoJson(text) orelse panic()) orelse panic()) != text) { failures.add("${name}: round trip"); }
          if ((formatGeoJson(cutGeoJsonAtAntimeridian(pieces, edges) orelse panic()) orelse panic()) != text) {
            failures.add("${name}: cut again");
          }
          let box = geoJsonBounds(pieces, planarEdges) as BoundingBox orelse panic();
          if (box.west < -180.0 || box.east > 180.0) { failures.add("${name}: longitudes"); }
          if (!(edges is PlanarEdgeModel)) {
            let before = geoJsonBounds(whole, edges, true) as BoundingBox orelse panic();
            let after = geoJsonBounds(pieces, edges, true) as BoundingBox orelse panic();
            if ((before.south - after.south).abs() > 1.0e-9 || (before.north - after.north).abs() > 1.0e-9 ||
              before.west != after.west || before.east != after.east) {
              failures.add("${name}: box ${sides(before)} then ${sides(after)}");
            }
          }
        } else if (v.length == 3) {
          points += 1;
          let p = new LatLon(n[1], n[2]);
          let here = pieces;
          let got = when (here) {
            is Polygon -> here.locate(p, edges);
            is MultiPolygon -> here.locate(p, edges);
            else -> pointOnBoundary;
          };
          if (got.index != (v[0].toInt32() orelse -1)) { failures.add("${name} at ${v[1]} ${v[2]}: ${got.toString()}"); }
        }
      }
      assert(crossings > 30 && points > 300) { "${crossings.toString()} ${points.toString()}" }
      let shown = failures.toList().slice(0, failures.length.min(5)).join("; ") { (s: String): String => s };
      assert(failures.length == 0) { "${failures.length.toString()} failures: ${shown}" }
    }
