# Point in polygon

Whether a point is inside a polygon depends on what its edges are, so
the edge model is always named:

- `planarEdges`: straight lines in the longitude and latitude plane, as
  RFC 7946 says GeoJSON's edges are. Nothing wraps: longitudes are
  plain numbers, so a polygon given across the antimeridian should be
  cut in two there, as RFC 7946 asks, and a polygon around a pole is a
  band reaching latitude 90 (`[-180, 80]` to `[180, 90]`, say). Fast,
  and what most GeoJSON tools assume, but a long edge strays far from
  the shortest path on the ground: an edge from (60, 0) to (60, 90)
  runs along the parallel, while the geodesic between them passes 7.8°
  further north.
- `new GeodesicEdgeModel(geodesic)`: geodesics on an ellipsoid, the
  shortest paths, as `Geodesic.polygonArea` takes them.
- `new RhumbEdgeModel(rhumb)`: rhumb lines, of constant heading,
  straight lines on a Mercator map.

Geodesic and rhumb edges wrap around the globe: any longitudes work,
edges go the short way in longitude (an edge 180° of longitude long
goes east, or over a pole), and a polygon may cross the antimeridian
uncut. A ring that doesn't go around a pole bounds the side without the
poles, whichever way it winds. A ring that goes around a pole once
bounds the side on its left for an exterior ring and on its right for
a hole, as RFC 7946's right-hand rule has it: an exterior ring going
east bounds the side to its north, and one going west, the side to
its south. Planar rings never wrap, and winding doesn't matter there.

Holes are taken away from their polygon, and a multipolygon holds the
points any of its polygons do. Rings follow the even-odd rule, so a
self-intersecting ring's loops alternate, whichever way they wind.

A point on an edge or a vertex is on the boundary, `pointOnBoundary`,
which `contains` counts as inside (the polygon is closed). Whether a
point is on an edge is decided without tolerances: exactly for planar
edges, in exact arithmetic where rounding could matter (see
orientation.temper.md), and for vertices and edges along meridians with
any edge model, and along the equator for geodesics. A point within
rounding of a geodesic or rhumb edge elsewhere (nanometers, for
geodesics) may come out on either side of it, or on it. A point at a
pole is on the boundary only when a vertex is there. Zeros of either
sign are the same.

## Edge models

    export sealed interface EdgeModel {}

    export class PlanarEdgeModel extends EdgeModel {}

    export let planarEdges = new PlanarEdgeModel();

    export class GeodesicEdgeModel extends EdgeModel {
      public geodesic: Geodesic;
      /** The same geodesic, computing only azimuths, all the edges need. */
      public azimuths: Geodesic;

      public constructor(geodesic: Geodesic) {
        this.geodesic = geodesic;
        this.azimuths = geodesic.withOutputs({ class: GeodesicOutputs, azimuths: true });
      }
    }

    export class RhumbEdgeModel(public rhumb: Rhumb) extends EdgeModel {}

## Results

    export class PointLocation(public index: Int) {
      @operator("==")
      public equals(other: PointLocation): Boolean { index == other.index }

      public toString(): String {
        when (index) {
          1 -> "inside";
          2 -> "on the boundary";
          else -> "outside";
        }
      }
    }

    export let pointOutside = new PointLocation(0);
    export let pointInside = new PointLocation(1);
    export let pointOnBoundary = new PointLocation(2);

## Locating points

A polygon's rings, its exterior first, then its holes; a
multipolygon's polygons. `Polygon.locate` and `MultiPolygon.locate`
call these.

    export let locateInRings(point: LatLon, rings: List<List<Position>>, edges: EdgeModel): PointLocation {
      if (rings.length == 0 || !(point.lat >= -90.0 && point.lat <= 90.0) || !isFinite(point.lon)) {
        return pointOutside;
      }
      let exterior = locateInRing(point, rings[0], edges, false);
      if (exterior != pointInside) { return exterior; }
      for (var i = 1; i < rings.length; i += 1) {
        let hole = locateInRing(point, rings[i], edges, true);
        if (hole == pointOnBoundary) { return pointOnBoundary; }
        if (hole == pointInside) { return pointOutside; }
      }
      pointInside
    }

    export let locateInPolygons(point: LatLon, polygons: List<List<List<Position>>>, edges: EdgeModel): PointLocation {
      var result = pointOutside;
      for (let rings of polygons) {
        let here = locateInRings(point, rings, edges);
        if (here == pointInside) { return pointInside; }
        if (here == pointOnBoundary) { result = pointOnBoundary; }
      }
      result
    }

### One ring

A ray from the point, north along its meridian (to the north pole, for
edges that wrap, and on without end for planar ones), crosses the ring
an odd number of times when the point and the ray's far end are on
different sides of it. The far end of a planar ray is outside every
ring. The north pole is inside a ring that goes around it once east
(once west, for a hole), by the right-hand rule, and outside any other.

Each edge `a` to `b` covers a range of longitudes: `x`, the point's
longitude less `a`'s, is in the half-open range from 0 toward `s`,
`b`'s less `a`'s, the short way round for wrapping edges. Counting
each edge's start but not its end counts a ray through a vertex once
when the ring crosses it there and twice (or not at all) when it only
touches. Then the edge crosses the ray if it's north of the point at
that longitude, and the point is on it if it's at the point's
latitude.

    let locateInRing(point: LatLon, ring: List<Position>, edges: EdgeModel, hole: Boolean): PointLocation {
      let n = ring.length;
      if (n == 0) { return pointOutside; }
      let wraps = !(edges is PlanarEdgeModel);
      let lat = point.lat;
      let atPole = wraps && (lat == 90.0 || lat == -90.0);
      var crossings = 0;
      var turned = 0.0;
      for (var i = 0; i < n; i += 1) {
        let a = ring[i].point;
        let b = ring[(i + 1) % n].point;
        let s = sweep(edges, a, b);
        turned += s;
        if (atPole) {
          if (a.lat == lat) { return pointOnBoundary; }
          continue;
        }
        let x = if (wraps) { angDiff(a.lon, point.lon).s } else { point.lon - a.lon };
        if (isZero(x) && ieeeEq(a.lat, lat)) { return pointOnBoundary; }
        if (isZero(s)) {
          // Along a meridian.
          if (isZero(x) && signOf(a.lat - lat) * signOf(b.lat - lat) <= 0) { return pointOnBoundary; }
          continue;
        }
        // Planar ranges by the signs of differences, which are exact.
        let inRange = if (wraps) { (x < 0.0) != (x < s) } else { lt0(x) != lt0(point.lon - b.lon) };
        if (inRange) {
          let above = northOf(edges, a, b, s, x, point);
          if (above == 0) { return pointOnBoundary; }
          if (above > 0) { crossings += 1; }
        }
      }
      if (!wraps) {
        return if ((crossings & 1) == 1) { pointInside } else { pointOutside };
      }
      // Turns around the poles, east positive; a hole's are reckoned
      // the other way.
      var turns = (turned / 360.0 + 0.5).floor().toInt32Unsafe();
      if (hole) { turns = -turns; }
      let northInside = turns > 0 && (turns & 1) == 1;
      // The south pole is on the other side when the ring separates
      // the poles.
      let southInside = northInside != ((turns & 1) == 1);
      if (atPole) {
        let inside = if (lat > 0.0) { northInside } else { southInside };
        return if (inside) { pointInside } else { pointOutside };
      }
      if (northInside != ((crossings & 1) == 1)) { pointInside } else { pointOutside }
    }

How far east an edge goes, in degrees: planar edges plainly, and
geodesic and rhumb ones the short way, east for exactly 180° unless a
geodesic goes west (on a prolate ellipsoid, along the equator).

    let sweep(edges: EdgeModel, a: LatLon, b: LatLon): Float64 {
      if (edges is GeodesicEdgeModel) {
        let s = angDiff(a.lon, b.lon).s;
        if (s == 180.0 && a.lat.abs() != 90.0 && b.lat.abs() != 90.0) {
          let azi = edges.azimuths.inverse(a, b).azi1;
          if (azi < 0.0 && azi > -180.0) { return -180.0; }
        }
        return s;
      }
      if (edges is RhumbEdgeModel) { return angDiff(a.lon, b.lon).s; }
      b.lon - a.lon
    }

Whether the edge, at the point's longitude, is north of the point (1),
south (-1), or at it (0). `x` is in the edge's range, and the ends are
taken as they are, so a vertex is exact. A geodesic or rhumb edge with
an end at a pole is the pole until it leaves along the other end's
meridian.

    let northOf(edges: EdgeModel, a: LatLon, b: LatLon, s: Float64, x: Float64, p: LatLon): Int {
      if (isZero(x)) { return signOf(a.lat - p.lat); }
      if (edges is PlanarEdgeModel) {
        if (ieeeEq(p.lon, b.lon)) { return signOf(b.lat - p.lat); }
        // North of the point when the point is on the edge's right
        // going east, or its left going west, exactly.
        let turn = signOf(orient2d(a.lon, a.lat, b.lon, b.lat, p.lon, p.lat));
        return if (s > 0.0) { -turn } else { turn };
      }
      if (x == s) { return signOf(b.lat - p.lat); }
      when (edges) {
        is GeodesicEdgeModel -> do {
          if (a.lat.abs() == 90.0) { return signOf(a.lat - p.lat); }
          if (b.lat.abs() == 90.0) { return signOf(b.lat - p.lat); }
          // Shortest geodesics from `a` to the points along the point's
          // meridian turn steadily, from north to south, as the points
          // go south, so the edge is north of the point when its
          // azimuth is nearer north than the point's.
          let geod = edges.azimuths;
          let toB = facing(geod.inverse(a, b).azi1, s);
          let toP = facing(geod.inverse(a, p).azi1, s);
          if (s > 0.0) { signOf(toP - toB) } else { signOf(toB - toP) }
        }
        is RhumbEdgeModel -> do {
          if (a.lat.abs() == 90.0) { return signOf(a.lat - p.lat); }
          if (b.lat.abs() == 90.0) { return signOf(b.lat - p.lat); }
          // Straight in longitude and isometric latitude.
          let r = edges.rhumb;
          let psiA = r.isometricLatitude(a.lat);
          let psiB = r.isometricLatitude(b.lat);
          let psi = psiA + (psiB - psiA) * (x / s);
          signOf(psi - r.isometricLatitude(p.lat))
        }
        else -> 0;
      }
    }

An azimuth on the side the edge goes, east (0 to 180) or west (-180 to
0), for the meridians and the antimeridian, which have either sign.

    let facing(azi: Float64, s: Float64): Float64 {
      if (s > 0.0) { if (azi < 0.0) { -azi } else { azi } } else { if (azi > 0.0) { -azi } else { azi } }
    }

## Tests

    let ringOf(points: List<List<Float64>>): List<Position> {
      let out = new ListBuilder<Position>();
      for (let p of points) { out.add(new Position(new LatLon(p[0], p[1]))); }
      out.toList()
    }

    /** Latitude, longitude pairs; the ring closes itself. */
    let polygonOf(rings: List<List<List<Float64>>>): Polygon {
      let out = new ListBuilder<List<Position>>();
      for (let r of rings) {
        let closed = r.toListBuilder();
        closed.add(r[0]);
        out.add(ringOf(closed.toList()));
      }
      new Polygon(out.toList())
    }

    let at(p: Polygon, lat: Float64, lon: Float64, edges: EdgeModel): String {
      p.locate(new LatLon(lat, lon), edges).toString()
    }

    let sphereGeodesic = new GeodesicEdgeModel((Ellipsoid.sphere(6371008.8) orelse panic()).geodesic());
    let sphereRhumb = new RhumbEdgeModel((Ellipsoid.sphere(6371008.8) orelse panic()).rhumb());
    let wgs84Geodesic = new GeodesicEdgeModel(wgs84.geodesic());
    let wgs84Rhumb = new RhumbEdgeModel(wgs84.rhumb());
    let models: List<EdgeModel> = [planarEdges, wgs84Geodesic, wgs84Rhumb];

RFC 7946's polygon with a hole (A.3): the same answers with every edge
model away from its edges, which are short and run along meridians and
parallels; but a geodesic between two points on a parallel bows
poleward, by 3.8 × 10⁻⁵° over the degree at the top here.

    test("RFC 7946's polygon with a hole") {
      let g = parseGeoJson("{\"type\":\"Polygon\",\"coordinates\":[[[100.0,0.0],[101.0,0.0],[101.0,1.0],[100.0,1.0],[100.0,0.0]],[[100.8,0.8],[100.8,0.2],[100.2,0.2],[100.2,0.8],[100.8,0.8]]]}") orelse panic();
      let p = g as Polygon;
      for (let m of models) {
        assert(at(p, 0.5, 100.1, m) == "inside");
        assert(at(p, 0.5, 100.5, m) == "outside");
        assert(at(p, 0.5, 99.0, m) == "outside");
        assert(at(p, 2.0, 100.5, m) == "outside");
        assert(at(p, 0.5, 100.0, m) == "on the boundary");
        assert(at(p, 0.5, 100.2, m) == "on the boundary");
        assert(at(p, 1.0, 101.0, m) == "on the boundary");
        assert(at(p, 0.2, 100.8, m) == "on the boundary");
        assert(at(p, 0.0, 100.5, m) == "on the boundary");
        assert(p.contains(new LatLon(0.0, 100.5), m));
        assert(!p.contains(new LatLon(0.5, 100.5), m));
      }
      // Along the parallel at 1°, planar and rhumb edges run on it;
      // the geodesic passes north of it.
      assert(at(p, 1.0, 100.5, planarEdges) == "on the boundary");
      assert(at(p, 1.0, 100.5, wgs84Rhumb) == "on the boundary");
      assert(at(p, 1.0, 100.5, wgs84Geodesic) == "inside");
      assert(at(p, 1.00003, 100.5, wgs84Geodesic) == "inside");
      assert(at(p, 1.00005, 100.5, wgs84Geodesic) == "outside");
    }

Rays through vertices, concave rings, and points level with vertices,
where crossing counts usually go wrong.

    test("planar: concave rings and points level with vertices") {
      // A W shape, as latitude, longitude.
      let w = polygonOf([[[0.0, 0.0], [0.0, 4.0], [3.0, 4.0], [1.0, 3.0], [3.0, 2.0], [1.0, 1.0], [3.0, 0.0]]]);
      assert(at(w, 0.5, 2.0, planarEdges) == "inside");
      assert(at(w, 2.0, 1.0, planarEdges) == "outside");
      assert(at(w, 2.0, 3.0, planarEdges) == "outside");
      assert(at(w, 2.0, 2.0, planarEdges) == "inside");
      assert(at(w, 1.0, 2.0, planarEdges) == "inside");
      assert(at(w, 3.0, 2.0, planarEdges) == "on the boundary");
      assert(at(w, 1.0, 1.0, planarEdges) == "on the boundary");
      assert(at(w, 1.0, 0.5, planarEdges) == "inside");
      assert(at(w, 3.0, 5.0, planarEdges) == "outside");
      assert(at(w, 3.0, -1.0, planarEdges) == "outside");
      // A diamond, with points level with its side vertices.
      let d = polygonOf([[[0.0, 1.0], [1.0, 2.0], [2.0, 1.0], [1.0, 0.0]]]);
      assert(at(d, 1.0, 1.0, planarEdges) == "inside");
      assert(at(d, 1.0, -1.0, planarEdges) == "outside");
      assert(at(d, 1.0, 3.0, planarEdges) == "outside");
      assert(at(d, 0.0, 0.0, planarEdges) == "outside");
      assert(at(d, 2.0, 1.0, planarEdges) == "on the boundary");
      // Winding doesn't matter, nor whether the ring is closed.
      let open = new Polygon([ringOf([[0.0, 1.0], [1.0, 0.0], [2.0, 1.0], [1.0, 2.0]])]);
      assert(at(open, 1.0, 1.0, planarEdges) == "inside");
      assert(at(open, 1.0, 3.0, planarEdges) == "outside");
      // No rings, or NaN: outside.
      assert(at(new Polygon([]), 0.0, 0.0, planarEdges) == "outside");
      assert(at(d, NaN, 1.0, planarEdges) == "outside");
    }

    test("multipolygons: RFC 7946's, and across the antimeridian") {
      let mp = parseGeoJson("{\"type\":\"MultiPolygon\",\"coordinates\":[[[[180.0,40.0],[180.0,50.0],[170.0,50.0],[170.0,40.0],[180.0,40.0]]],[[[-170.0,40.0],[-170.0,50.0],[-180.0,50.0],[-180.0,40.0],[-170.0,40.0]]]]}") orelse panic();
      let m = mp as MultiPolygon;
      for (let e of models) {
        assert(m.locate(new LatLon(45.0, 175.0), e) == pointInside);
        assert(m.locate(new LatLon(45.0, -175.0), e) == pointInside);
        assert(m.locate(new LatLon(45.0, 0.0), e) == pointOutside);
        assert(m.locate(new LatLon(55.0, 175.0), e) == pointOutside);
        // The cut: the boundary of both halves.
        assert(m.locate(new LatLon(45.0, 180.0), e) == pointOnBoundary);
        assert(m.locate(new LatLon(45.0, -180.0), e) == pointOnBoundary);
      }
      // Geodesic and rhumb edges wrap, so the polygon needn't be cut.
      let uncut = polygonOf([[[40.0, 170.0], [40.0, -170.0], [50.0, -170.0], [50.0, 170.0]]]);
      assert(at(uncut, 45.0, 180.0, wgs84Geodesic) == "inside");
      assert(at(uncut, 45.0, -175.0, wgs84Rhumb) == "inside");
      assert(at(uncut, 45.0, 0.0, wgs84Geodesic) == "outside");
      // Planar edges don't: this is a band around the other side.
      assert(at(uncut, 45.0, 180.0, planarEdges) == "outside");
      assert(at(uncut, 45.0, 0.0, planarEdges) == "inside");
      assert(at(uncut, 45.0, 0.0, wgs84Rhumb) == "outside");
    }

Polygons around a pole. GeoJSON's planar form reaches the pole as a
band; geodesic and rhumb rings go around, east for the cap to the north
(the right-hand rule), and a hole the other way.

    test("around the poles") {
      let band = parseGeoJson("{\"type\":\"Polygon\",\"coordinates\":[[[-180,80],[180,80],[180,90],[-180,90],[-180,80]]]}") orelse panic();
      let b = band as Polygon;
      assert(at(b, 85.0, 0.0, planarEdges) == "inside");
      assert(at(b, 75.0, 0.0, planarEdges) == "outside");
      assert(at(b, 90.0, 10.0, planarEdges) == "on the boundary");
      let east = polygonOf([[[80.0, 0.0], [80.0, 90.0], [80.0, 180.0], [80.0, -90.0]]]);
      let west = polygonOf([[[80.0, 0.0], [80.0, -90.0], [80.0, 180.0], [80.0, 90.0]]]);
      for (let e of [wgs84Geodesic, wgs84Rhumb, sphereGeodesic, sphereRhumb]) {
        assert(at(east, 85.0, 45.0, e) == "inside");
        assert(at(east, 90.0, 0.0, e) == "inside");
        assert(at(east, 70.0, 45.0, e) == "outside");
        assert(at(east, -90.0, 0.0, e) == "outside");
        assert(at(west, 85.0, 45.0, e) == "outside");
        assert(at(west, -30.0, 45.0, e) == "inside");
        assert(at(west, -90.0, 0.0, e) == "inside");
        assert(at(east, 80.0, 90.0, e) == "on the boundary");
      }
      // Along the parallel, rhumb edges are on it, geodesics poleward.
      assert(at(east, 80.0, 45.0, wgs84Rhumb) == "on the boundary");
      assert(at(east, 80.5, 45.0, wgs84Geodesic) == "outside");
      assert(at(east, 80.5, 45.0, wgs84Rhumb) == "inside");
      // A cap with a hole at the pole: exterior east, hole west.
      let ring = polygonOf([
        [[60.0, 0.0], [60.0, 120.0], [60.0, -120.0]],
        [[85.0, 0.0], [85.0, -120.0], [85.0, 120.0]],
      ]);
      for (let e of [wgs84Geodesic, wgs84Rhumb]) {
        assert(at(ring, 75.0, 10.0, e) == "inside");
        assert(at(ring, 89.0, 10.0, e) == "outside");
        assert(at(ring, 90.0, 10.0, e) == "outside");
        assert(at(ring, 40.0, 10.0, e) == "outside");
      }
      // Rings through a pole: the pole is on the boundary.
      let wedge = polygonOf([[[90.0, 0.0], [70.0, 0.0], [70.0, 90.0]]]);
      for (let e of [wgs84Geodesic, wgs84Rhumb]) {
        assert(at(wedge, 85.0, 45.0, e) == "inside");
        assert(at(wedge, 85.0, 135.0, e) == "outside");
        assert(at(wedge, 85.0, -45.0, e) == "outside");
        assert(at(wedge, 90.0, 45.0, e) == "on the boundary");
        assert(at(wedge, 80.0, 0.0, e) == "on the boundary");
      }
      // An edge from (60, 0) to (60, 180) goes over the north pole.
      let over = polygonOf([[[60.0, 0.0], [60.0, 180.0], [50.0, 90.0]]]);
      assert(at(over, 70.0, 90.0, wgs84Geodesic) == "inside");
      assert(at(over, 70.0, -90.0, wgs84Geodesic) == "outside");
      assert(at(over, 55.0, 90.0, wgs84Geodesic) == "inside");
    }

The difference edges make: a quadrant from the equator to 60° north,
whose top edge, from (60, 90) to (60, 0), is the parallel itself as a
rhumb line or planar edge, but as a geodesic passes 67.8°N at 45°E.

    test("planar, geodesic, and rhumb edges differ") {
      let q = polygonOf([[[0.0, 0.0], [0.0, 90.0], [60.0, 90.0], [60.0, 0.0]]]);
      assert(at(q, 61.0, 45.0, planarEdges) == "outside");
      assert(at(q, 61.0, 45.0, wgs84Rhumb) == "outside");
      assert(at(q, 61.0, 45.0, wgs84Geodesic) == "inside");
      assert(at(q, 67.75, 45.0, wgs84Geodesic) == "inside");
      assert(at(q, 67.85, 45.0, wgs84Geodesic) == "outside");
      // Along the equator, geodesics run on it.
      assert(at(q, 0.0, 45.0, wgs84Geodesic) == "on the boundary");
      assert(at(q, 30.0, 0.0, wgs84Geodesic) == "on the boundary");
    }

Points next to each edge's midpoint, a meter to either side, found with
Geodessa's own geodesics: inside on the left of each counterclockwise
edge, outside on the right, for polygons small and large, near a pole
and across the antimeridian.

    test("geodesic edges: a meter either side of each edge") {
      let geod = wgs84.geodesic();
      let shapes: List<List<List<Float64>>> = [
        [[10.0, 10.0], [12.0, 30.0], [40.0, 35.0], [35.0, 12.0]],
        [[-30.0, 170.0], [-35.0, -160.0], [-10.0, -165.0], [-5.0, 175.0]],
        [[70.0, 0.0], [75.0, 100.0], [80.0, -150.0], [75.0, -60.0]],
        [[-1.0, -1.0], [-1.0, 1.0], [1.0, 1.0], [1.0, -1.0]],
        [[0.0, 0.0], [-50.0, 60.0], [10.0, 120.0], [50.0, 60.0]],
      ];
      for (let shape of shapes) {
        let p = polygonOf([shape]);
        let n = shape.length;
        for (var i = 0; i < n; i += 1) {
          let a = new LatLon(shape[i][0], shape[i][1]);
          let b = new LatLon(shape[(i + 1) % n][0], shape[(i + 1) % n][1]);
          let r = geod.inverse(a, b);
          let mid = geod.line(a, r.azi1).position(r.s12 / 2.0);
          let left = geod.direct(mid.point2, mid.azi2 - 90.0, 1.0).point2;
          let right = geod.direct(mid.point2, mid.azi2 + 90.0, 1.0).point2;
          assert(p.locate(left, wgs84Geodesic) == pointInside) { "${shape[0][0].toString()} edge ${i.toString()}" }
          assert(p.locate(right, wgs84Geodesic) == pointOutside) { "${shape[0][0].toString()} edge ${i.toString()}" }
        }
      }
    }

Cases from scripts/pip.py (pip-cases.temper.md): planar ones in exact
rational arithmetic, and geodesic and rhumb ones on a sphere, by vector
algebra and Mercator coordinates, sharing no code with these.

    test("generated cases") {
      let failures = new ListBuilder<String>();
      var ring: List<Position> = [];
      var edges: EdgeModel = planarEdges;
      var name = "";
      var count = 0;
      for (let line of pipCaseText.split("\n")) {
        if (line == "") { continue; }
        let v = line.split(" ");
        let first = v[0];
        if (first == "planar" || first == "geodesic" || first == "rhumb") {
          name = "${first} ${v[1]}";
          edges = when (first) {
            "planar" -> planarEdges;
            "geodesic" -> sphereGeodesic;
            else -> sphereRhumb;
          };
          let out = new ListBuilder<Position>();
          for (var i = 2; i + 1 < v.length; i += 2) {
            out.add(new Position(new LatLon(v[i].toFloat64() orelse panic(), v[i + 1].toFloat64() orelse panic())));
          }
          ring = out.toList();
        } else {
          let want = first.toInt32() orelse panic();
          let point = new LatLon(v[1].toFloat64() orelse panic(), v[2].toFloat64() orelse panic());
          let got = locateInRings(point, [ring], edges).index;
          count += 1;
          if (got != want) {
            failures.add("${name} at ${v[1]} ${v[2]}: ${got.toString()}, not ${want.toString()}");
          }
        }
      }
      assert(count > 1000) { count.toString() }
      let shown = failures.toList().slice(0, failures.length.min(10)).join("; ") { (s: String): String => s };
      assert(failures.length == 0) { "${failures.length.toString()} failures: ${shown}" }
    }

Planar edges are decided exactly (see orientation.temper.md): a point
on an edge is on the boundary even when the edge's differences round,
and one an ulp off it is inside or outside, whichever it is. Zeros of
either sign are the same. Cases from scripts/orientation.py
(orientation-cases.temper.md): points rounded from edges, and nudged.

    test("planar: points within rounding of edges") {
      // Longitude 3 times latitude, exactly at each of these, though
      // the differences round.
      let a = new LatLon(0.7500000000000018, 3.0 * 0.7500000000000018);
      let b = new LatLon(28.5000000000001, 3.0 * 28.5000000000001);
      let on = new LatLon(9.765625000000043, 3.0 * 9.765625000000043);
      let tri = new Polygon([[new Position(a), new Position(b), new Position(new LatLon(0.0, 80.0)), new Position(a)]]);
      assert(tri.locate(on, planarEdges) == pointOnBoundary);
      assert(tri.locate(new LatLon(on.lat + 1.0e-12, on.lon), planarEdges) == pointOutside);
      assert(tri.locate(new LatLon(on.lat - 1.0e-12, on.lon), planarEdges) == pointInside);
      // Negative zeros.
      let square = polygonOf([[[-0.0, -0.0], [-0.0, 1.0], [1.0, 1.0], [1.0, -0.0]]]);
      assert(at(square, 0.0, 0.0, planarEdges) == "on the boundary");
      assert(at(square, 0.0, 0.5, planarEdges) == "on the boundary");
      assert(at(square, 0.5, 0.0, planarEdges) == "on the boundary");
      assert(at(square, -0.0, 1.0, planarEdges) == "on the boundary");
      assert(at(square, 0.5, -0.0, planarEdges) == "on the boundary");
      assert(at(square, 0.5, 0.5, planarEdges) == "inside");

      let failures = new ListBuilder<String>();
      var ring: List<Position> = [];
      var count = 0;
      for (let line of nearEdgeCaseText.split("\n")) {
        let v = line.split(" ");
        if (v[0] == "ring") {
          let out = new ListBuilder<Position>();
          for (var i = 1; i + 1 < v.length; i += 2) {
            out.add(new Position(new LatLon(v[i].toFloat64() orelse panic(), v[i + 1].toFloat64() orelse panic())));
          }
          ring = out.toList();
        } else if (v[0] == "at") {
          let want = v[1].toInt32() orelse panic();
          let point = new LatLon(v[2].toFloat64() orelse panic(), v[3].toFloat64() orelse panic());
          let got = locateInRings(point, [ring], planarEdges).index;
          count += 1;
          if (got != want) { failures.add("${line}: ${got.toString()}"); }
        }
      }
      assert(count > 300) { count.toString() }
      let shown = failures.toList().slice(0, failures.length.min(10)).join("; ") { (s: String): String => s };
      assert(failures.length == 0) { "${failures.length.toString()} failures: ${shown}" }
    }
