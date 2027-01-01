# Clipping

The part of a shape in a box: `clipGeoJson` clips any GeoJSON object
to a `BoundingBox`, its sides included, with planar edges, as GeoJSON's
are, straight in longitude and latitude. Lines come out in pieces, one
for each stretch in the box, and polygons as the pieces of their area
in the box, holes and all.

A box across the antimeridian, with `west` past `east` as RFC 7946
writes it, is two boxes, from `west` to 180 and from -180 to `east`,
and what's in either comes out. Planar edges take longitudes as plain
numbers, so a shape that crosses the antimeridian should be cut there
first (`cutGeoJsonAtAntimeridian`), as RFC 7946 asks.

Geodesic and rhumb edges aren't supported yet, and throw an
`InvalidClip`: a rhumb line crosses a meridian or a parallel where
straight lines do in Mercator's plane, so rhumb shapes could be clipped
exactly there, but a geodesic bulges poleward of the parallels that
bound a box, so the part of a geodesic polygon in a box has sides that
aren't geodesics.

    export class InvalidClip(public message: String) extends GeodessaError {
      public toString(): String { message }
    }

A box must have finite sides, latitudes in [-90, 90] with `south` no
more than `north`, and longitudes in [-180, 180], or it throws an
`InvalidClip`; anything `formatGeoJson` would refuse throws an
`InvalidGeoJson`.

    export let clipGeoJson(g: GeoJson, box: BoundingBox, edges: EdgeModel): GeoJson throws GeodessaError {
      if (!(edges is PlanarEdgeModel)) { throw new InvalidClip("only planar edges can be clipped, so far"); }
      try checkClipBox(box);
      try checkGeoJson(g, "$");
      // Adding 0 makes -0 plain 0, which Temper orders before it.
      let s = box.south + 0.0;
      let w = box.west + 0.0;
      let n = box.north + 0.0;
      let e = box.east + 0.0;
      let boxes = if (w <= e) {
        [new ClipBox(s, w, n, e)]
      } else {
        [new ClipBox(s, w, n, 180.0), new ClipBox(s, -180.0, n, e)]
      };
      clipObject(g, boxes)
    }

    let checkClipBox(box: BoundingBox): Void throws GeodessaError {
      for (let lat of [box.south, box.north]) {
        if (!(lat >= -90.0 && lat <= 90.0)) { throw new InvalidClip("a box's latitudes must be in [-90, 90]"); }
      }
      for (let lon of [box.west, box.east]) {
        if (!(lon >= -180.0 && lon <= 180.0)) { throw new InvalidClip("a box's longitudes must be in [-180, 180]"); }
      }
      if (box.south > box.north && !ieeeEq(box.south, box.north)) {
        throw new InvalidClip("a box's south must be no more than its north");
      }
    }

What comes out: a point outside the box gives an empty multipoint, as
a point has no empty form, and a multipoint keeps the points in the
box. A line string gives a line string for one piece, or none (empty),
and a multiline string for more; a polygon, the same with polygons and
multipolygons; multiline strings and multipolygons stay as they are.
Collections and features keep every member, empty or not, and their
properties and foreign members; a `bbox` member is computed afresh for
what's left (across the antimeridian if it was), or dropped when
nothing is.

    let clipObject(g: GeoJson, boxes: List<ClipBox>): GeoJson {
      when (g) {
        is Point -> if (inSome(g.position, boxes)) {
          g
        } else {
          new MultiPoint([], null, g.foreignMembers)
        };
        is MultiPoint -> do {
          let kept = g.positions.filter { p => inSome(p, boxes) };
          new MultiPoint(kept, clipBoxed(g.bbox, new MultiPoint(kept)), g.foreignMembers)
        }
        is LineString -> do {
          let pieces = clipLines([g.positions], boxes);
          let out: Geometry = if (pieces.length == 0) {
            new LineString([])
          } else if (pieces.length == 1) {
            new LineString(pieces[0])
          } else {
            new MultiLineString(pieces)
          };
          withBox(out, clipBoxed(g.bbox, out), g.foreignMembers)
        }
        is MultiLineString -> do {
          let pieces = clipLines(g.lines, boxes);
          new MultiLineString(pieces, clipBoxed(g.bbox, new MultiLineString(pieces)), g.foreignMembers)
        }
        is Polygon -> do {
          let pieces = clipPolygons([g.rings], boxes);
          let out: Geometry = if (pieces.length == 0) {
            new Polygon([])
          } else if (pieces.length == 1) {
            new Polygon(pieces[0])
          } else {
            new MultiPolygon(pieces)
          };
          withBox(out, clipBoxed(g.bbox, out), g.foreignMembers)
        }
        is MultiPolygon -> do {
          let pieces = clipPolygons(g.polygons, boxes);
          new MultiPolygon(pieces, clipBoxed(g.bbox, new MultiPolygon(pieces)), g.foreignMembers)
        }
        is GeometryCollection -> do {
          let parts = g.geometries.map { part => clipObject(part, boxes) as Geometry orelse panic() };
          new GeometryCollection(parts, clipBoxed(g.bbox, new GeometryCollection(parts)), g.foreignMembers)
        }
        is Feature -> do {
          let geometry = g.geometry;
          var part: Geometry? = null;
          if (geometry != null) { part = clipObject(geometry, boxes) as Geometry orelse panic(); }
          new Feature(part, g.properties, g.id, clipBoxed(g.bbox, new Feature(part, null)), g.foreignMembers)
        }
        is FeatureCollection -> do {
          let features = g.features.map { f => clipObject(f, boxes) as Feature orelse panic() };
          new FeatureCollection(features, clipBoxed(g.bbox, new FeatureCollection(features)), g.foreignMembers)
        }
        else -> g;
      }
    }

    let clipBoxed(old: BoundingBox?, g: GeoJson): BoundingBox? {
      if (old == null) { return null; }
      geoJsonBounds(g, planarEdges, old.west > old.east)
    }

    let withBox(g: Geometry, bbox: BoundingBox?, members: Map<String, JsonSyntaxTree>): Geometry {
      when (g) {
        is LineString -> new LineString(g.positions, bbox, members);
        is MultiLineString -> new MultiLineString(g.lines, bbox, members);
        is Polygon -> new Polygon(g.rings, bbox, members);
        is MultiPolygon -> new MultiPolygon(g.polygons, bbox, members);
        else -> g;
      }
    }

    let inSome(p: Position, boxes: List<ClipBox>): Boolean {
      for (let b of boxes) { if (b.holds(p)) { return true; } }
      false
    }

## The box

A box that doesn't cross the antimeridian. Comparisons are by the sign
of differences, which IEEE arithmetic gets exactly, so -0 and 0 are
the same, as Temper's `<` wouldn't have them.

    class ClipBox(public south: Float64, public west: Float64, public north: Float64, public east: Float64) {
      public holds(p: Position): Boolean {
        ge0(p.lat - south) && ge0(north - p.lat) && ge0(p.lon - west) && ge0(east - p.lon)
      }

How far round the box a point on its sides is, counterclockwise from
the south-west corner: east along the south side, north along the
east side, west along the north side, and south along the west side,
so the box is on the left.

      public around(p: Position): Float64 {
        let width = east - west;
        let height = north - south;
        if (ieeeEq(p.lat, south)) { return p.lon - west; }
        if (ieeeEq(p.lon, east)) { return width + (p.lat - south); }
        if (ieeeEq(p.lat, north)) { return width + height + (east - p.lon); }
        2.0 * width + height + (north - p.lat)
      }

      public get perimeter(): Float64 { 2.0 * (east - west + north - south) }

      /** The corners, counterclockwise from the south-west one. */
      public get corners(): List<Position> {
        [
          new Position(new LatLon(south, west)), new Position(new LatLon(south, east)),
          new Position(new LatLon(north, east)), new Position(new LatLon(north, west)),
        ]
      }
    }

## Segments

The part of the segment from `a` to `b` in the box, by Liang and
Barsky's method: the range of the segment's parameter `t`, from 0 at
`a` to 1 at `b`, inside each side, narrowed side by side; null when
it's empty. Its ends are `a` and `b` themselves when the range reaches
them (`fromA` and `toB`), and otherwise where the segment crosses the
side that ended the range, exactly on that side.

The range's ends are compared exactly, by signs: each side's `t` is a
quotient of differences, and the comparison of two, one from a
meridian and one from a parallel, is which side of the segment their
corner is on (see orientation.temper.md). So a segment within rounding
of a corner misses the box or crosses it as it truly does.

    class Visible(public fromA: Boolean, public toB: Boolean, public from: Position, public to: Position) {}

    let visiblePart(a: Position, b: Position, box: ClipBox): Visible? {
      let dx = b.lon - a.lon;
      let dy = b.lat - a.lat;
      // The sides that set the range's ends, or -1 for 0 and 1.
      var side0 = -1;
      var side1 = -1;
      for (var k = 0; k < 4; k += 1) {
        let d = if (k < 2) { dx } else { dy };
        if (isZero(d)) {
          // Parallel to the side: out when a is beyond it.
          let q = when (k) {
            0 -> a.lon - box.west;
            1 -> box.east - a.lon;
            2 -> a.lat - box.south;
            else -> box.north - a.lat;
          };
          if (lt0(q)) { return null; }
          continue;
        }
        // Entering: the west side going east, and so on.
        let entering = (k == 0 || k == 2) == (d > 0.0);
        let vsStart = if (side0 < 0) { sideVsEnd(k, a, b, box, false) } else { sideVsSide(k, side0, a, b, box) };
        let vsEnd = if (side1 < 0) { sideVsEnd(k, a, b, box, true) } else { sideVsSide(k, side1, a, b, box) };
        if (entering) {
          if (vsEnd > 0) { return null; }
          if (vsStart > 0) { side0 = k; }
        } else {
          if (vsStart < 0) { return null; }
          if (vsEnd < 0) { side1 = k; }
        }
      }
      let from = if (side0 < 0) { a } else if (sideVsEnd(side0, a, b, box, true) == 0) { b } else { crossing(a, b, side0, box) };
      let to = if (side1 < 0) { b } else if (sideVsEnd(side1, a, b, box, false) == 0) { a } else { crossing(a, b, side1, box) };
      new Visible(side0 < 0, side1 < 0, from, to)
    }

Side `k`'s `t` is `(side - a) / (b - a)`, in longitude for the west (0)
and east (1) sides and latitude for the south (2) and north (3). Its
sign less 0 (or, with `atB`, less 1, `(side - b) / (b - a)`), exactly:

    let sideVsEnd(k: Int, a: Position, b: Position, box: ClipBox, atB: Boolean): Int {
      let end = if (atB) { b } else { a };
      if (k < 2) {
        signOf(sideOf(k, box) - end.lon) * signOf(b.lon - a.lon)
      } else {
        signOf(sideOf(k, box) - end.lat) * signOf(b.lat - a.lat)
      }
    }

The sign of side `i`'s `t` less side `j`'s. Along the same axis, it's
the sides' order; across, with `i` a meridian at `x` and `j` a
parallel at `y`, `t_i - t_j` is `((x - ax) dy - (y - ay) dx) / (dx
dy)`, whose numerator is minus the orientation of `a`, `b`, and the
corner `(x, y)`.

    let sideVsSide(i: Int, j: Int, a: Position, b: Position, box: ClipBox): Int {
      let dx = signOf(b.lon - a.lon);
      let dy = signOf(b.lat - a.lat);
      if ((i < 2) == (j < 2)) {
        return signOf(sideOf(i, box) - sideOf(j, box)) * (if (i < 2) { dx } else { dy });
      }
      let x = sideOf(if (i < 2) { i } else { j }, box);
      let y = sideOf(if (i < 2) { j } else { i }, box);
      let turn = signOf(orient2d(a.lon, a.lat, b.lon, b.lat, x, y));
      let meridianFirst = -turn * dx * dy;
      if (i < 2) { meridianFirst } else { -meridianFirst }
    }

    let sideOf(k: Int, box: ClipBox): Float64 {
      when (k) {
        0 -> box.west;
        1 -> box.east;
        2 -> box.south;
        else -> box.north;
      }
    }

Where the segment crosses a side (west, east, south, then north), from
whichever end comes first by longitude, then latitude, so an edge
crosses at the same point both ways, as two polygons sharing it need;
the other coordinate is kept within the box, against rounding.

    let crossing(a: Position, b: Position, side: Int, box: ClipBox): Position {
      let first = a.lon < b.lon || (a.lon == b.lon && a.lat < b.lat);
      let o = if (first) { a } else { b };
      let d = if (first) { b } else { a };
      var lat = 0.0;
      var lon = 0.0;
      var t = 0.0;
      if (side < 2) {
        lon = if (side == 0) { box.west } else { box.east };
        t = (lon - o.lon) / (d.lon - o.lon);
        lat = (o.lat + t * (d.lat - o.lat)).max(box.south).min(box.north);
      } else {
        lat = if (side == 2) { box.south } else { box.north };
        t = (lat - o.lat) / (d.lat - o.lat);
        lon = (o.lon + t * (d.lon - o.lon)).max(box.west).min(box.east);
      }
      let x = o.altitude;
      let y = d.altitude;
      let altitude: Float64? = if (x != null && y != null) { x + (y - x) * t } else { null };
      new Position(new LatLon(lat, lon), altitude)
    }

## Lines

A line's runs in the box: each segment's part, joined to the run
before when that ended at the segment's start; a run that's only a
point, touching the box, is dropped.

    let clipLines(lines: List<List<Position>>, boxes: List<ClipBox>): List<List<Position>> {
      let out = new ListBuilder<List<Position>>();
      for (let line of lines) {
        for (let box of boxes) {
          for (let run of runsOf(line, 0, line.length - 1, box)) { out.add(run); }
        }
      }
      out.toList()
    }

The runs of `count` edges from position `start` on, wrapping round a
ring's positions but its closing one when `start` isn't 0.

    let runsOf(ps: List<Position>, start: Int, count: Int, box: ClipBox): List<List<Position>> {
      let out = new ListBuilder<List<Position>>();
      let m = if (start == 0) { ps.length } else { ps.length - 1 };
      var run = new ListBuilder<Position>();
      var open = false;
      for (var j = 0; j < count; j += 1) {
        let a = ps[(start + j) % m];
        let b = ps[(start + j + 1) % m];
        if (a.lat == b.lat && a.lon == b.lon) { continue; }
        let v = visiblePart(a, b, box);
        if (v == null) {
          addRun(out, run.toList());
          run = new ListBuilder<Position>();
          open = false;
          continue;
        }
        if (!open || !v.fromA) {
          addRun(out, run.toList());
          run = new ListBuilder<Position>();
          run.add(v.from);
        }
        let last = run[run.length - 1];
        if (last.lat != v.to.lat || last.lon != v.to.lon) { run.add(v.to); }
        open = v.toB;
        if (!open) {
          addRun(out, run.toList());
          run = new ListBuilder<Position>();
        }
      }
      addRun(out, run.toList());
      out.toList()
    }

    let addRun(out: ListBuilder<List<Position>>, run: List<Position>): Void {
      if (run.length >= 2) { out.add(run); }
    }

## Polygons

A ring wholly in the box stays as it is. One that crosses the box's
sides is cut into arcs, its runs in the box, each from where it comes
in to where it goes out, and the pieces are traced as cutting at the
antimeridian traces them: each arc, from where it leaves the box, goes
counterclockwise round the box's sides to the next arc's start, which
keeps the polygon on the left, as every ring is first wound, exterior
rings counterclockwise and holes clockwise. So a box cutting through a
hole leaves a notch, and arms of a polygon that leave the box and come
back make separate pieces, where Sutherland and Hodgman's method would
join them along the box's side. A ring with no arcs is outside the
box, or around it: an exterior ring around the box makes the box a
piece (unless holes cut it), and a hole around it leaves nothing.
Holes wholly in the box go in the piece around them. Pieces with no
area are dropped, and so are spikes left along the sides, where a ring
runs along a side and back.

    let clipPolygons(polygons: List<List<List<Position>>>, boxes: List<ClipBox>): List<List<List<Position>>> {
      let out = new ListBuilder<List<List<Position>>>();
      for (let rings of polygons) {
        for (let box of boxes) {
          for (let piece of clipRings(rings, box)) { out.add(piece); }
        }
      }
      out.toList()
    }

    let clipRings(rings: List<List<Position>>, box: ClipBox): List<List<List<Position>>> {
      if (rings.length == 0 || !(box.north > box.south) || !(box.east > box.west)) { return []; }
      let arcs = new ListBuilder<List<Position>>();
      let holes = new ListBuilder<List<Position>>();
      let center = new LatLon((box.south + box.north) / 2.0, (box.west + box.east) / 2.0);
      for (var r = 0; r < rings.length; r += 1) {
        var ring = deduplicated(rings[r]);
        if (ring.length < 4) { continue; }
        var outside = -1;
        for (var i = 0; i + 1 < ring.length; i += 1) {
          if (!box.holds(ring[i])) {
            outside = i;
            break;
          }
        }
        if (outside < 0) {
          if (r == 0) { return [rings]; }
          holes.add(rings[r]);
          continue;
        }
        let sign = planarAreaSign(ring);
        if ((r == 0 && sign < 0) || (r > 0 && sign > 0)) {
          let reversed = ring.toListBuilder();
          reversed.reverse();
          ring = reversed.toList();
          outside = ring.length - 2 - outside;
        }
        let ringArcs = runsOf(ring, outside, ring.length - 1, box);
        if (ringArcs.length == 0) {
          let around = locateInRings(center, [ring], planarEdges) == pointInside;
          if (around != (r == 0)) { return []; }
          continue;
        }
        for (let arc of ringArcs) { arcs.add(arc); }
      }
      let pieces = if (arcs.length == 0) {
        let c = box.corners;
        [[c[0], c[1], c[2], c[3], c[0]]]
      } else {
        tracedRound(arcs.toList(), box)
      };
      let homes = new ListBuilder<ListBuilder<List<Position>>>();
      for (let piece of pieces) {
        let rings = new ListBuilder<List<Position>>();
        rings.add(piece);
        homes.add(rings);
      }
      for (let hole of holes.toList()) {
        for (var k = 0; k < pieces.length; k += 1) {
          var where = pointOnBoundary;
          for (let p of hole) {
            where = locateInRings(p.point, [pieces[k]], planarEdges);
            if (where != pointOnBoundary) { break; }
          }
          if (where == pointInside) {
            homes[k].add(hole);
            break;
          }
        }
      }
      homes.toList().map { rings => rings.toList() }
    }

The pieces, traced round the box from the arcs.

    let tracedRound(arcs: List<List<Position>>, box: ClipBox): List<List<Position>> {
      let perimeter = box.perimeter;
      let corners = box.corners;
      let cornersAround = corners.map { c => box.around(c) };
      let used = new ListBuilder<Boolean>();
      for (var k = 0; k < arcs.length; k += 1) { used.add(false); }
      let out = new ListBuilder<List<Position>>();
      for (var first = 0; first < arcs.length; first += 1) {
        if (used[first]) { continue; }
        let ring = new ListBuilder<Position>();
        var a = first;
        while (true) {
          used[a] = true;
          for (let p of arcs[a]) { ring.add(p); }
          let exit = arcs[a][arcs[a].length - 1];
          let from = box.around(exit);
          // The next start along, the first arc winning ties.
          var next = -1;
          var best = Infinity;
          for (var b = 0; b < arcs.length; b += 1) {
            var d = box.around(arcs[b][0]) - from;
            if (d < 0.0) { d += perimeter; }
            if (d < best || (d == best && b == first)) {
              best = d;
              next = b;
            }
          }
          // The corners passed on the way, in order.
          var start = 0;
          while (start < 4 && cornersAround[start] <= from) { start += 1; }
          for (var k = 0; k < 4; k += 1) {
            let c = (start + k) % 4;
            var dc = cornersAround[c] - from;
            if (dc < 0.0) { dc += perimeter; }
            if (dc > 0.0 && dc < best) {
              ring.add(new Position(corners[c].point, exit.altitude));
            }
          }
          if (next == first || used[next]) { break; }
          a = next;
        }
        ring.add(ring[0]);
        let closed = withoutSpikes(deduplicated(ring.toList()));
        if (closed.length >= 4 && planarAreaSign(closed) != 0) { out.add(closed); }
      }
      out.toList()
    }

A closed ring without the spikes a ring running along a side and back
leaves: positions where the ring turns right round, found exactly (see
orientation.temper.md).

    let withoutSpikes(ring: List<Position>): List<Position> {
      var open = ring.slice(0, ring.length - 1);
      var spike = 0;
      while (spike >= 0 && open.length >= 3) {
        let n = open.length;
        spike = -1;
        for (var i = 0; i < n; i += 1) {
          if (turnsBack(open[(i + n - 1) % n], open[i], open[(i + 1) % n])) {
            spike = i;
            break;
          }
        }
        if (spike >= 0) {
          let kept = open.toListBuilder();
          kept.splice(spike, 1);
          open = deduplicated(kept.toList());
        }
      }
      if (open.length == 0) { return []; }
      let out = open.toListBuilder();
      out.add(open[0]);
      out.toList()
    }

    let turnsBack(a: Position, b: Position, c: Position): Boolean {
      if (signOf(orient2d(a.lon, a.lat, b.lon, b.lat, c.lon, c.lat)) != 0) { return false; }
      // On a line, so it turns back when c is on a's side of b.
      reverses(a.lon, b.lon, c.lon) || reverses(a.lat, b.lat, c.lat)
    }

    let reverses(p: Float64, q: Float64, r: Float64): Boolean { signOf(q - p) * signOf(r - q) < 0 }

## Tests

    let clipBox(south: Float64, west: Float64, north: Float64, east: Float64): BoundingBox {
      new BoundingBox(new LatLon(south, west), new LatLon(north, east))
    }

    let clipped(text: String, box: BoundingBox): String {
      formatGeoJson(clipGeoJson(parseGeoJson(text) orelse panic(), box, planarEdges) orelse panic()) orelse panic()
    }

    let clipProblem(g: GeoJson, box: BoundingBox, edges: EdgeModel): String {
      do {
        clipGeoJson(g, box, edges);
        "ok"
      } catch (e) {
        when (e) {
          is InvalidClip -> e.toString();
          is InvalidGeoJson -> e.toString();
          else -> "other error";
        }
      }
    }

A polygon or multipolygon as text that doesn't depend on where its
rings start or the order of its polygons: each ring from its least
position (by longitude, then latitude), and the polygons sorted.

    let piecesKey(g: GeoJson): String {
      let polygons: List<List<List<Position>>> = when (g) {
        is Polygon -> if (g.rings.length == 0) { [] } else { [g.rings] };
        is MultiPolygon -> g.polygons;
        else -> [];
      };
      let keys = polygons.map { rings =>
        rings.map { ring =>
          let n = ring.length - 1;
          var k = 0;
          for (var i = 1; i < n; i += 1) {
            if (ring[i].lon < ring[k].lon || (ring[i].lon == ring[k].lon && ring[i].lat < ring[k].lat)) { k = i; }
          }
          let parts = new ListBuilder<String>();
          for (var i = 0; i < n; i += 1) {
            let p = ring[(k + i) % n];
            parts.add("${p.lon.toString()},${p.lat.toString()}");
          }
          parts.toList().join(" ") { (s: String): String => s }
        }.join(" | ") { (s: String): String => s }
      };
      keys.sorted { (a: String, b: String): Int => if (a < b) { -1 } else if (a > b) { 1 } else { 0 } }.join(" ; ") { (s: String): String => s }
    }

    let samePieces(text: String, box: BoundingBox, want: String): Boolean {
      let got = clipGeoJson(parseGeoJson(text) orelse panic(), box, planarEdges) orelse panic();
      piecesKey(got) == piecesKey(parseGeoJson(want) orelse panic())
    }

    let square = clipBox(0.0, 0.0, 10.0, 10.0);

Lines: through the box, in and out again, along its sides, and
touching only a corner, which leaves nothing; crossings are exactly on
the sides, with altitudes along the way.

    test("lines") {
      let inside = "{\"type\":\"LineString\",\"coordinates\":[[1.0,1.0],[2.0,5.0],[9.0,9.0]]}";
      assert(clipped(inside, square) == inside);
      assert(clipped("{\"type\":\"LineString\",\"coordinates\":[[-5.0,5.0],[15.0,5.0]]}", square) ==
        "{\"type\":\"LineString\",\"coordinates\":[[0.0,5.0],[10.0,5.0]]}");
      assert(clipped("{\"type\":\"LineString\",\"coordinates\":[[-5.0,5.0,0.0],[5.0,5.0,10.0],[5.0,15.0,20.0],[8.0,15.0,0.0],[8.0,5.0,5.0]]}", square) ==
        "{\"type\":\"MultiLineString\",\"coordinates\":[[[0.0,5.0,5.0],[5.0,5.0,10.0],[5.0,10.0,15.0]],[[8.0,10.0,2.5],[8.0,5.0,5.0]]]}") {
        clipped("{\"type\":\"LineString\",\"coordinates\":[[-5.0,5.0,0.0],[5.0,5.0,10.0],[5.0,15.0,20.0],[8.0,15.0,0.0],[8.0,5.0,5.0]]}", square)
      }
      // Along the sides: in the box.
      assert(clipped("{\"type\":\"LineString\",\"coordinates\":[[-5.0,0.0],[10.0,0.0],[10.0,20.0]]}", square) ==
        "{\"type\":\"LineString\",\"coordinates\":[[0.0,0.0],[10.0,0.0],[10.0,10.0]]}");
      // Outside, or touching only a corner: nothing.
      assert(clipped("{\"type\":\"LineString\",\"coordinates\":[[20.0,0.0],[20.0,10.0]]}", square) ==
        "{\"type\":\"LineString\",\"coordinates\":[]}");
      assert(clipped("{\"type\":\"LineString\",\"coordinates\":[[-5.0,5.0],[0.0,10.0],[-5.0,15.0]]}", square) ==
        "{\"type\":\"LineString\",\"coordinates\":[]}");
      // Diagonally through a corner and out the far side.
      assert(clipped("{\"type\":\"LineString\",\"coordinates\":[[-5.0,-5.0],[15.0,15.0]]}", square) ==
        "{\"type\":\"LineString\",\"coordinates\":[[0.0,0.0],[10.0,10.0]]}");
      let multi = "{\"type\":\"MultiLineString\",\"coordinates\":[[[20.0,0.0],[20.0,10.0]],[[5.0,-5.0],[5.0,5.0]]]}";
      assert(clipped(multi, square) == "{\"type\":\"MultiLineString\",\"coordinates\":[[[5.0,0.0],[5.0,5.0]]]}");
    }

    test("points") {
      assert(clipped("{\"type\":\"Point\",\"coordinates\":[5.0,5.0]}", square) == "{\"type\":\"Point\",\"coordinates\":[5.0,5.0]}");
      assert(clipped("{\"type\":\"Point\",\"coordinates\":[10.0,0.0]}", square) == "{\"type\":\"Point\",\"coordinates\":[10.0,0.0]}");
      assert(clipped("{\"type\":\"Point\",\"coordinates\":[11.0,0.0]}", square) == "{\"type\":\"MultiPoint\",\"coordinates\":[]}");
      assert(clipped("{\"type\":\"MultiPoint\",\"coordinates\":[[11.0,0.0],[1.0,2.0],[-1.0,2.0]]}", square) ==
        "{\"type\":\"MultiPoint\",\"coordinates\":[[1.0,2.0]]}");
    }

Polygons inside, outside, around the box, and in pieces: a U whose
arms cross the box's top, and a box cutting a hole, which becomes a
notch in the side.

    test("polygons") {
      let inside = "{\"type\":\"Polygon\",\"coordinates\":[[[1.0,1.0],[9.0,1.0],[9.0,9.0],[1.0,9.0],[1.0,1.0]],[[4.0,4.0],[4.0,6.0],[6.0,6.0],[6.0,4.0],[4.0,4.0]]]}";
      assert(clipped(inside, square) == inside);
      // Sharing the box's corners and sides, inside: the same.
      let flush = "{\"type\":\"Polygon\",\"coordinates\":[[[0.0,0.0],[10.0,0.0],[10.0,10.0],[0.0,10.0],[0.0,0.0]]]}";
      assert(clipped(flush, square) == flush);
      assert(clipped("{\"type\":\"Polygon\",\"coordinates\":[[[20.0,20.0],[30.0,20.0],[30.0,30.0],[20.0,20.0]]]}", square) ==
        "{\"type\":\"Polygon\",\"coordinates\":[]}");
      // Outside, sharing a side: nothing.
      assert(clipped("{\"type\":\"Polygon\",\"coordinates\":[[[10.0,0.0],[20.0,0.0],[20.0,10.0],[10.0,10.0],[10.0,0.0]]]}", square) ==
        "{\"type\":\"Polygon\",\"coordinates\":[]}");
      // Around the box: the box.
      let around = "{\"type\":\"Polygon\",\"coordinates\":[[[-5.0,-5.0],[15.0,-5.0],[15.0,15.0],[-5.0,15.0],[-5.0,-5.0]]]}";
      assert(samePieces(around, square, flush));
      // In a hole: nothing; around a hole in the box: the box and it.
      let holed = "{\"type\":\"Polygon\",\"coordinates\":[[[-5.0,-5.0],[15.0,-5.0],[15.0,15.0],[-5.0,15.0],[-5.0,-5.0]],[[-2.0,-2.0],[-2.0,12.0],[12.0,12.0],[12.0,-2.0],[-2.0,-2.0]]]}";
      assert(clipped(holed, square) == "{\"type\":\"Polygon\",\"coordinates\":[]}");
      let small = "{\"type\":\"Polygon\",\"coordinates\":[[[-5.0,-5.0],[15.0,-5.0],[15.0,15.0],[-5.0,15.0],[-5.0,-5.0]],[[4.0,4.0],[4.0,6.0],[6.0,6.0],[6.0,4.0],[4.0,4.0]]]}";
      assert(samePieces(small, square, "{\"type\":\"Polygon\",\"coordinates\":[[[0.0,0.0],[10.0,0.0],[10.0,10.0],[0.0,10.0],[0.0,0.0]],[[4.0,4.0],[4.0,6.0],[6.0,6.0],[6.0,4.0],[4.0,4.0]]]}"));
      // A U, its arms through the top: two pieces.
      let u = "{\"type\":\"Polygon\",\"coordinates\":[[[2.0,-5.0],[8.0,-5.0],[8.0,15.0],[6.0,15.0],[6.0,5.0],[4.0,5.0],[4.0,15.0],[2.0,15.0],[2.0,-5.0]]]}";
      assert(samePieces(u, clipBox(8.0, 0.0, 10.0, 10.0),
        "{\"type\":\"MultiPolygon\",\"coordinates\":[[[[2.0,8.0],[4.0,8.0],[4.0,10.0],[2.0,10.0],[2.0,8.0]]],[[[6.0,8.0],[8.0,8.0],[8.0,10.0],[6.0,10.0],[6.0,8.0]]]]}"));
      assert(samePieces(u, square, "{\"type\":\"Polygon\",\"coordinates\":[[[2.0,0.0],[8.0,0.0],[8.0,10.0],[6.0,10.0],[6.0,5.0],[4.0,5.0],[4.0,10.0],[2.0,10.0],[2.0,0.0]]]}"));
      // A hole across the box's east side: a notch.
      let notched = "{\"type\":\"Polygon\",\"coordinates\":[[[-5.0,-5.0],[15.0,-5.0],[15.0,15.0],[-5.0,15.0],[-5.0,-5.0]],[[8.0,4.0],[8.0,6.0],[12.0,6.0],[12.0,4.0],[8.0,4.0]]]}";
      assert(samePieces(notched, square,
        "{\"type\":\"Polygon\",\"coordinates\":[[[0.0,0.0],[10.0,0.0],[10.0,4.0],[8.0,4.0],[8.0,6.0],[10.0,6.0],[10.0,10.0],[0.0,10.0],[0.0,0.0]]]}"));
      // A hole cutting the box in two.
      let split = "{\"type\":\"Polygon\",\"coordinates\":[[[-5.0,-5.0],[15.0,-5.0],[15.0,15.0],[-5.0,15.0],[-5.0,-5.0]],[[-2.0,4.0],[-2.0,6.0],[12.0,6.0],[12.0,4.0],[-2.0,4.0]]]}";
      assert(samePieces(split, square,
        "{\"type\":\"MultiPolygon\",\"coordinates\":[[[[0.0,0.0],[10.0,0.0],[10.0,4.0],[0.0,4.0],[0.0,0.0]]],[[[0.0,6.0],[10.0,6.0],[10.0,10.0],[0.0,10.0],[0.0,6.0]]]]}"));
      // Wound the wrong way, the pieces still by the right-hand rule.
      let clockwise = "{\"type\":\"Polygon\",\"coordinates\":[[[-5.0,5.0],[5.0,15.0],[15.0,5.0],[5.0,-5.0],[-5.0,5.0]]]}";
      let diamond = clipGeoJson(parseGeoJson(clockwise) orelse panic(), square, planarEdges) orelse panic();
      assert(geoJsonWindingProblems(diamond).length == 0);
      assert(samePieces(clockwise, square, "{\"type\":\"Polygon\",\"coordinates\":[[[0.0,0.0],[10.0,0.0],[10.0,10.0],[0.0,10.0],[0.0,0.0]]]}"));
      // Along a side from inside, then out: no spike left along it.
      let ell = "{\"type\":\"Polygon\",\"coordinates\":[[[0.0,0.0],[20.0,0.0],[20.0,10.0],[10.0,10.0],[10.0,5.0],[0.0,5.0],[0.0,0.0]]]}";
      assert(clipped(ell, square) == "{\"type\":\"Polygon\",\"coordinates\":[[[10.0,5.0],[0.0,5.0],[0.0,0.0],[10.0,0.0],[10.0,5.0]]]}") { clipped(ell, square) }
    }

Boxes across the antimeridian: RFC 7946's polygon cut there, and its
line, clipped to a box from 175°E to 175°W.

    test("boxes across the antimeridian") {
      let box = clipBox(42.0, 175.0, 48.0, -175.0);
      let cut = "{\"type\":\"MultiPolygon\",\"coordinates\":[[[[180.0,40.0],[180.0,50.0],[170.0,50.0],[170.0,40.0],[180.0,40.0]]],[[[-170.0,40.0],[-170.0,50.0],[-180.0,50.0],[-180.0,40.0],[-170.0,40.0]]]]}";
      assert(samePieces(cut, box,
        "{\"type\":\"MultiPolygon\",\"coordinates\":[[[[175.0,42.0],[180.0,42.0],[180.0,48.0],[175.0,48.0],[175.0,42.0]]],[[[-180.0,42.0],[-175.0,42.0],[-175.0,48.0],[-180.0,48.0],[-180.0,42.0]]]]}"));
      let line = "{\"type\":\"MultiLineString\",\"coordinates\":[[[170.0,45.0],[180.0,45.0]],[[-180.0,45.0],[-170.0,45.0]]]}";
      assert(clipped(line, box) == "{\"type\":\"MultiLineString\",\"coordinates\":[[[175.0,45.0],[180.0,45.0]],[[-180.0,45.0],[-175.0,45.0]]]}") { clipped(line, box) }
      // The whole world: as it was.
      let world = clipBox(-90.0, -180.0, 90.0, 180.0);
      assert(clipped(cut, world) == cut);
      assert(clipped(line, world) == line);
    }

    test("features, collections, bbox, and what can't be clipped") {
      let f = "{\"type\":\"FeatureCollection\",\"features\":[{\"type\":\"Feature\",\"id\":7,\"bbox\":[-5.0,5.0,15.0,5.0],\"geometry\":{\"type\":\"GeometryCollection\",\"geometries\":[{\"type\":\"LineString\",\"coordinates\":[[-5.0,5.0],[15.0,5.0]]}]},\"properties\":{\"name\":\"x\"},\"title\":\"kept\"},{\"type\":\"Feature\",\"geometry\":null,\"properties\":null}]}";
      assert(clipped(f, square) == "{\"type\":\"FeatureCollection\",\"features\":[{\"type\":\"Feature\",\"id\":7,\"bbox\":[0.0,5.0,10.0,5.0],\"geometry\":{\"type\":\"GeometryCollection\",\"geometries\":[{\"type\":\"LineString\",\"coordinates\":[[0.0,5.0],[10.0,5.0]]}]},\"properties\":{\"name\":\"x\"},\"title\":\"kept\"},{\"type\":\"Feature\",\"geometry\":null,\"properties\":null}]}") { clipped(f, square) }
      let line = new LineString([new Position(new LatLon(0.0, 0.0)), new Position(new LatLon(1.0, 1.0))]);
      assert(clipProblem(line, clipBox(5.0, 0.0, 4.0, 1.0), planarEdges) == "a box's south must be no more than its north");
      assert(clipProblem(line, clipBox(0.0, 0.0, 95.0, 1.0), planarEdges) == "a box's latitudes must be in [-90, 90]");
      assert(clipProblem(line, clipBox(0.0, NaN, 5.0, 1.0), planarEdges) == "a box's longitudes must be in [-180, 180]");
      assert(clipProblem(line, clipBox(0.0, 0.0, 5.0, 190.0), planarEdges) == "a box's longitudes must be in [-180, 180]");
      assert(clipProblem(line, square, new GeodesicEdgeModel(wgs84.geodesic())) == "only planar edges can be clipped, so far") {
        clipProblem(line, square, new GeodesicEdgeModel(wgs84.geodesic()))
      }
      assert(clipProblem(new LineString([new Position(new LatLon(0.0, 0.0))]), square, planarEdges) ==
        "a line string needs 2 or more positions at $['coordinates']");
    }

The README's example.

    test("README") {
      let zone = parseGeoJson("{\"type\":\"Polygon\",\"coordinates\":[[[0,0],[90,0],[90,60],[0,60],[0,0]]]}") orelse panic();
      let box = new BoundingBox(new LatLon(30.0, 45.0), new LatLon(90.0, 180.0));
      let text = formatGeoJson(clipGeoJson(zone, box, planarEdges) orelse panic()) orelse panic();
      assert(text == "{\"type\":\"Polygon\",\"coordinates\":[[[90.0,30.0],[90.0,60.0],[45.0,60.0],[45.0,30.0],[90.0,30.0]]]}") { text }
    }

Cases from scripts/clip.py (clip-cases.temper.md), in exact rational
arithmetic, sharing no code with these: lines' pieces, within 10⁻⁹°;
and polygons' areas in the box, within a part in 10⁹, and points
inside or outside what's clipped. What's clipped also has every
position in the box, rings of four positions or more that end where
they start, with area, wound by the right-hand rule or as given, and
doesn't change when clipped again.

    test("generated cases") {
      let failures = new ListBuilder<String>();
      var box = square;
      var name = "";
      var lineName = "";
      var lines = 0;
      var points = 0;
      var want = new ListBuilder<List<Float64>>();
      var got: List<List<Position>> = [];
      var shape: GeoJson = new MultiPolygon([]);
      var rings = new ListBuilder<List<Position>>();
      var area = 0.0;
      let pairs = fn (n: List<Float64>, from: Int): List<Position> {
        let out = new ListBuilder<Position>();
        for (var i = from; i + 1 < n.length; i += 2) { out.add(new Position(new LatLon(n[i], n[i + 1]))); }
        out.toList()
      };
      let inBox = fn (p: Position): Boolean {
        p.lat >= box.south && p.lat <= box.north &&
          (if (box.west <= box.east) { p.lon >= box.west && p.lon <= box.east } else { p.lon >= box.west || p.lon <= box.east })
      };
      let finishLine = fn (): Void {
        if (lineName == "") { return; }
        let name = lineName;
        lineName = "";
        if (got.length != want.length) {
          failures.add("${name}: ${got.length.toString()} pieces, not ${want.length.toString()}");
          return;
        }
        for (var k = 0; k < got.length; k += 1) {
          let w = want[k];
          var ok = got[k].length * 2 == w.length;
          for (var i = 0; ok && i < got[k].length; i += 1) {
            ok = (got[k][i].lat - w[2 * i]).abs() <= 1.0e-9 && (got[k][i].lon - w[2 * i + 1]).abs() <= 1.0e-9;
          }
          if (!ok) { failures.add("${name}: piece ${k.toString()}"); }
        }
      };
      let finishPolygon = fn (): Void {
        if (rings.length == 0) { return; }
        let polygon = new Polygon(rings.toList());
        rings = new ListBuilder<List<Position>>();
        let clippedShape = clipGeoJson(polygon, box, planarEdges) orelse panic();
        shape = clippedShape;
        let pieces: List<List<List<Position>>> = when (clippedShape) {
          is Polygon -> if (clippedShape.rings.length == 0) { [] } else { [clippedShape.rings] };
          is MultiPolygon -> clippedShape.polygons;
          else -> [];
        };
        var total = 0.0;
        for (let piece of pieces) {
          for (var r = 0; r < piece.length; r += 1) {
            let ring = piece[r];
            let a = (planarArea(ring) / 2.0).abs();
            total += if (r == 0) { a } else { -a };
            if (ring.length < 4 || ring[0].lat != ring[ring.length - 1].lat || ring[0].lon != ring[ring.length - 1].lon || isZero(a)) {
              failures.add("${name}: ring ${ring.length.toString()}");
            }
            for (let p of ring) { if (!inBox(p)) { failures.add("${name}: ${p.lat.toString()} ${p.lon.toString()} outside"); } }
          }
        }
        if ((total - area).abs() > 1.0e-9 * area.max(1.0)) { failures.add("${name}: area ${total.toString()}, not ${area.toString()}"); }
        let text = formatGeoJson(clippedShape) orelse panic();
        if ((formatGeoJson(clipGeoJson(clippedShape, box, planarEdges) orelse panic()) orelse panic()) != text) {
          failures.add("${name}: clipped again");
        }
      };
      for (let line of clipCaseText.split("\n")) {
        if (line == "") { continue; }
        let v = line.split(" ");
        let n = v.map { x => x.toFloat64() orelse NaN };
        if (v[0] == "line" || v[0] == "polygon") {
          finishLine();
          finishPolygon();
          box = clipBox(n[1], n[2], n[3], n[4]);
        }
        if (v[0] == "line") {
          lines += 1;
          lineName = line;
          want = new ListBuilder<List<Float64>>();
          let ps = pairs(n, 5);
          let out = clipGeoJson(new MultiLineString([ps]), box, planarEdges) orelse panic();
          got = (out as MultiLineString orelse panic()).lines;
        } else if (v[0] == "piece") {
          want.add(n.slice(1, n.length));
        } else if (v[0] == "polygon") {
          area = n[5];
          rings = new ListBuilder<List<Position>>();
        } else if (v[0] == "ring") {
          let ring = pairs(n, 1).toListBuilder();
          ring.add(ring[0]);
          rings.add(ring.toList());
        } else {
          if (rings.length > 0) {
            name = "polygon at ${rings[0][0].lat.toString()} ${rings[0][0].lon.toString()}";
            finishPolygon();
          }
          points += 1;
          let p = new LatLon(n[1], n[2]);
          let here = shape;
          let at = when (here) {
            is Polygon -> here.locate(p, planarEdges);
            is MultiPolygon -> here.locate(p, planarEdges);
            else -> pointOnBoundary;
          };
          if (at.index != (v[0].toInt32() orelse -1)) { failures.add("${name} at ${v[1]} ${v[2]}: ${at.toString()}"); }
        }
      }
      finishLine();
      finishPolygon();
      assert(lines >= 60 && points >= 1000) { "${lines.toString()} ${points.toString()}" }
      let shown = failures.toList().slice(0, failures.length.min(5)).join("; ") { (s: String): String => s };
      assert(failures.length == 0) { "${failures.length.toString()} failures: ${shown}" }
    }

Which sides a segment crosses, and whether it misses the box, are
decided exactly (see orientation.temper.md), so a segment within
rounding of a corner, or ending within rounding of a side, is in the
box or not as it truly is; cases from scripts/orientation.py
(orientation-cases.temper.md). And spikes are found exactly.

    test("segments within rounding of corners and sides") {
      let failures = new ListBuilder<String>();
      var count = 0;
      for (let line of clipEdgeCaseText.split("\n")) {
        let v = line.split(" ");
        if (v[0] != "clip") { continue; }
        let n = v.slice(1, v.length).map { x => x.toFloat64() orelse panic() };
        let box = new ClipBox(n[1], n[2], n[3], n[4]);
        let a = new Position(new LatLon(n[5], n[6]));
        let b = new Position(new LatLon(n[7], n[8]));
        let part = visiblePart(a, b, box);
        let got = if (part == null) { -1 } else { (if (part.fromA) { 2 } else { 0 }) + (if (part.toB) { 1 } else { 0 }) };
        count += 1;
        if (got.toFloat64() != n[0]) { failures.add("${line}: ${got.toString()}"); }
      }
      assert(count >= 150) { count.toString() }
      let shown = failures.toList().slice(0, failures.length.min(5)).join("; ") { (s: String): String => s };
      assert(failures.length == 0) { "${failures.length.toString()} failures: ${shown}" }
      // On the line y = 3x, exactly, though the differences round.
      let p = fn (x: Float64): Position { new Position(new LatLon(3.0 * x, x)) };
      assert(turnsBack(p(1234.5000000000064), p(3.051757812500007e-5), p(98.76562500000034)));
      assert(!turnsBack(p(3.051757812500007e-5), p(98.76562500000034), p(1234.5000000000064)));
      assert(!turnsBack(p(1234.5000000000064), p(3.051757812500007e-5), new Position(new LatLon(3.0 * 98.76562500000034 + 1.0e-12, 98.76562500000034))));
    }
