# Plan

Geodessa is geospatial math and formats in pure Temper: one source,
the same results in C++, C#, Java, JavaScript, Lua, Python, and Rust.
Most of phase 1 is built, and phase 2 has begun (see
[Status](#status)); the rest is a plan, and open to change.

## Why

Geospatial code is everywhere (delivery radii, geofences, store
finders, fitness apps, games), and much of it quietly uses the wrong
formula, edge model, or axis order. Haversine on a sphere is off by up
to about 0.5% on the real ellipsoid; Vincenty's method fixes that but
fails to converge for nearly antipodal points; Karney's algorithms are
accurate to nanometers and always converge, but have full ports in
only some languages, and Lua has none. A geofence checked in a Python
backend, a JavaScript frontend, and a Lua game server should agree.

## Principles

- **Pure Temper first.** `@connected` only with a pure fallback. Math
  core lacks (hypot, cbrt, atanh, copysign, IEEE remainder) is written
  here, as candidates for core later.
- **Name the order.** Points are `LatLon` objects (latitude first, in
  degrees), never loose numbers, in arguments and results alike, so
  the API never guesses lon/lat versus lat/lon; lon/lat only where a
  format demands it (GeoJSON, tiles' x and y).
- **Honest labels.** Sphere formulas are there, fast and simple, with
  their error stated; geodesics are the default for anything that
  matters.
- **Conformance from authoritative sources**, vendored with
  attribution, on every backend.
- **Same answers everywhere.** Integer results (geohash, tiles,
  cells) must match bit for bit; floating-point ones within tested
  tolerances, since hosts' `sin`, `cos`, and `atan2` may differ in the
  last bit.

## Status

Built and tested on all seven backends, plus Temper's interpreter, Lua
5.1, and LuaJIT:

- Math helpers (`math.temper.md`), internal: hypot, cbrt, atanh,
  copySign, exact degree reduction, `sincosd`, `atan2d`, and error-free
  sums.
- Ellipsoids by `(a, f)`, `(a, b)`, or a radius, oblate or prolate;
  WGS84, GRS80, and IAU WGCCRE 2015 bodies.
- Frames: geodetic ⇄ ECEF (closed form, after Vermeille), ENU, NED,
  and AER.
- Sphere formulas: distance (robust and haversine), bearings,
  destination, midpoint, cross-track, along-track.
- Karney's geodesics: inverse, direct, lines, arc positions, waypoints,
  reduced length, geodesic scales, and area under a geodesic, with a
  1,000-geodesic sample of Karney's test set and GeographicLib's own
  regression cases, plus reference geodesics on other bodies; a mask
  of wanted outputs, as GeographicLib's, which polygons use too.
- Polygons (`polygon.temper.md`): GeographicLib's `PolygonArea`, point
  by point or edge by edge, tentative points and edges, reversed and
  unsigned areas, polylines; all of its Planimeter cases.
- Rhumb lines (`rhumb.temper.md`): inverse, direct, lines, waypoints,
  exact for any flattening (Carlson's elliptic integrals for the
  meridian distance, quadrature of the parallel's radius for nearly
  east-west lines), GeographicLib's pole conventions; checked against
  numerical integration on five ellipsoids, f = -1 to 1/2.
- Coordinate strings (`dms.temper.md`): GeographicLib's DMS formatting
  (correct rounding, carries, zero fill, hemispheres; Unicode, ASCII,
  and colon styles) and parsing (marks and their Unicode lookalikes,
  colons, spaces, signs, hemispheres, error positions), and lat/lon
  pairs whose order is named by the function or the letters. ISO 6709
  strings (`iso6709.temper.md`), both ways: degrees, minutes, or
  seconds, heights, and CRSs, strict but for a missing `/` and a
  height without a CRS, both common.
- Geohash (`geohash.temper.md`): encode, decode to bounds, neighbors,
  exact on every backend; vectors from an independent implementation.
  Redis's 52-bit form (`geohash-redis.temper.md`): GEOADD's scores,
  GEOPOS's cells, and GEOHASH's strings, both ways, by Redis's own
  arithmetic, checked against its code run on its tests' points; and
  covering a box with cells (`geohash-cover.temper.md`)
  at a length, or the longest within a cell budget, sorted, across the
  antimeridian and at the poles.
- Web Mercator (`tiles.temper.md`): tiles, pixels, bounds, quadkeys,
  parents and children, EPSG:3857 meters, with the latitude clamp.
- Projections: transverse Mercator by Krüger's sixth-order series
  (Karney, 2011) and polar stereographic, on any ellipsoid, with
  convergence and scale; UTM and UPS by GeographicLib's `UTMUPS` rules
  (standard and forced zones, Norway and Svalbard, limits); MGRS
  strings both ways, every precision, with the band checks; checked
  against cases computed independently in 50-digit arithmetic.
- GeoJSON (`geojson.temper.md`): RFC 7946 read from text or std/json
  trees, checked by every rule a parser can check, with the JSON path
  of any problem, and written back the same on every backend; foreign
  members kept; windings reported and fixed on request.
- Point in polygon (`point-in-polygon.temper.md`) with a named edge
  model: planar (GeoJSON's), geodesic, or rhumb, holes and
  multipolygons, a defined boundary, and geodesic and rhumb rings
  across the antimeridian and around the poles.
- Bounding boxes (`bounds.temper.md`) of GeoJSON objects and of
  Geodessa's polygons and lines, per edge model (geodesics' bulges
  included, poles inside rings), across the antimeridian when that's
  narrower; and cutting lines and polygons at the antimeridian
  (`antimeridian.temper.md`), as RFC 7946 asks, holes and polar rings
  included. The tour reads GeoJSON too.
- Simplification (`simplify.temper.md`): Douglas and Peucker's
  algorithm for lines and rings, with tolerances in meters for
  geodesic and rhumb edges (the distance to the nearest point of the
  edge, by iteration) and degrees for planar ones; rings keep four
  positions or more. Clipping (`clip.temper.md`) to boxes, across the
  antimeridian too, with planar edges: lines by Liang and Barsky's
  method, and polygons by tracing arcs round the box, so holes become
  notches and separate parts stay separate. The tour simplifies and
  clips GeoJSON too, and the site shows both on Australia's coastline.
- Exact orientation (`orientation.temper.md`): Shewchuk's adaptive
  test, pure Temper, the same on every backend, so planar point in
  polygon, windings, clipping's side tests, and simplification's
  planar distances are decided exactly within rounding of edges; and
  checking that holes lie inside their exterior ring
  (`geoJsonHoleProblems`).

## Phase 1: geodesics and points

Left to do:

- **Rhumb areas and rhumb polygons** (GeographicLib's `S12` for rhumb
  lines, and `PolygonArea` over rhumb edges).
- **Coordinate strings:** checking the DMS rules against
  GeographicLib's own DMS tests (its JavaScript package,
  geographiclib-dms, MIT, would need approval to fetch).
- **Geohash:** cross-checks against more implementations (other
  libraries' covers).
- **Site:** built: a live globe (geodesic, rhumb line, and sphere
  between two points, or a polygon's area, on Earth, the Moon, Mars, or
  Saturn, with Natural Earth's coastlines), the tour in every language,
  simplifying and clipping a coastline live, and the benchmarks. Still to come: geohash cells drawn on the globe,
  more of the DMS formats live, and benchmarks against more of each
  language's usual libraries.
- **Exact geodesics for large flattening:** the sixth-order series
  are round-off accurate for |f| up to about 1/50, but lose accuracy
  beyond (about 0.6 mm on Jupiter and 1 cm on Saturn in the tests).
  GeographicLib's `GeodesicExact`, with elliptic integrals, would fix
  that; or more series terms.
- **Speed:** fixed-size coefficient storage instead of list builders
  would cut work (the mask of wanted outputs is built: about 10%
  faster inverse problems and 30 to 40% faster direct ones when only
  some outputs are needed). Optimized builds
  ([benchmarks.md](benchmarks.md)): about a quarter of
  geographiclib-geodesic's speed in JavaScript and a third of
  geographiclib's in Python; C++ and Java about 300,000 inverse
  problems a second. Benchmarks against more languages' libraries
  come with the site.

## Later phases

2. **Shapes and GeoJSON:** GeoJSON (RFC 7946) parse, validate, and
   format, winding, and point in polygon with an explicit edge model
   (planar, geodesic, rhumb), bounding boxes computed from shapes, and
   cutting at the antimeridian, simplification, and planar clipping are
   built, with exact orientation for planar edges and hole checks.
   Next: clipping rhumb
   edges (exact, as straight lines in Mercator's plane) and geodesic
   ones (whose box sides along parallels aren't geodesics, so they
   need a decision), Visvalingam and Whyatt's simplification (by
   area), and simplification that keeps rings from crossing. Faster repeated point in polygon tests (an index of
   edges by latitude) when big polygons call for it.
3. **Cells:** Open Location Code, S2-compatible cell IDs,
   H3-compatible indexing, each with its official test data
   (implemented from published formats, not translated code, given
   the licenses).
4. **Binary formats and more geodesics:** WKT, WKB, EWKB, geodesic
   intersections, nearest point on a line (UTM, UPS, and MGRS, planned
   here, are built). Maybe GeographicLib's `TransverseMercatorExact`,
   for points far from the central meridian or large flattening, and
   zone transfers (`UTMUPS::Transfer`).
5. **Datum transformations:** Helmert seven- and fourteen-parameter
   transformations, and time-dependent frames such as ITRF realizations
   at epochs (ITRF2014, ITRF2020, and their plate motion models), with
   published parameters as test data. Grid-based shifts (NTv2, NADCON)
   stay out.
6. **Maybe:** a spatial index, a few more projections, an opt-in
   deterministic math mode with pure-Temper trigonometry.

## Leave out

Full PROJ, datum grids, and EPSG databases; polygon boolean operations
and buffers; rendering, routing, geocoding; Shapefile, GeoPackage, KML;
Vincenty (mentioned only to show where it fails); units and time zones.

## Open questions

1. Point in polygon's default edge model: none for now (always
   explicit, `planarEdges` being what GeoJSON reads); keep it that way,
   or default to planar?

is it risky to default to planar? what do people expect?

2. S2 and H3 compatibility under Apache-2.0 OR MIT: clean-room from
   documents, or Apache-only modules?

i'd prefer clean room if it limits our normal licensing otherwise.

3. hypot, cbrt, atanh, and Float64 bit casts: core additions, or
   library code as now?

we can todo core additions for later. juggling too much right now. so do them here for now, but keep them internal.

4. Deterministic trigonometry: a std proposal later, or never?

can todo this also.

5. The IAU body radii were transcribed from the 2015 report's tables;
   check them against the report itself (and any newer report) before
   1.0.

sounds good.

6. GeoJSON positions with a fourth number or more: refused now (RFC
   7946 lets parsers ignore them, but ignoring them loses data on a
   round trip); keep them instead, as extra numbers on a `Position`?

what do people expect?

7. Generic names (`Point`, `Polygon`, `Feature`) for the GeoJSON
   objects, meant as Geodessa's shapes for WKT and WKB later too: keep
   them, or prefix them (`GeoJsonPoint`)?

if we don't need to prefix, let's not, since modules already namespace across temper and backends.