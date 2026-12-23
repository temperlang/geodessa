# Plan

Geodessa is geospatial math and formats in pure Temper: one source,
the same results in C++, C#, Java, JavaScript, Lua, Python, and Rust.
Part of phase 1 is built (see [Status](#status)); the rest is a plan,
and open to change.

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
- **Name the order.** Latitude first everywhere, in degrees; the API
  never guesses lon/lat versus lat/lon.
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

- Math helpers (`math.temper.md`): hypot, cbrt, atanh, copySign, exact
  degree reduction, `sincosd`, `atan2d`, and error-free sums.
- Ellipsoids by `(a, f)`, `(a, b)`, or a radius, oblate or prolate;
  WGS84, GRS80, and IAU WGCCRE 2015 bodies.
- Frames: geodetic ⇄ ECEF (closed form, after Vermeille), ENU, NED,
  and AER.
- Sphere formulas: distance (robust and haversine), bearings,
  destination, midpoint, cross-track, along-track.
- Karney's geodesics: inverse, direct, lines, arc positions, waypoints,
  reduced length, geodesic scales, and area under a geodesic, with a
  1,000-geodesic sample of Karney's test set and GeographicLib's own
  regression cases, plus reference geodesics on other bodies.

## Phase 1: geodesics and points

Left to do:

- **Polygon area and perimeter** on the ellipsoid (GeographicLib's
  `PolygonArea`), any size, poles included, from the area under each
  edge already computed; and GeographicLib's Planimeter cases.
- **Rhumb lines:** distance, azimuth, destination (GeographicLib's
  `Rhumb`), from the isometric latitude and the meridian distance, with
  divided differences for nearly east-west lines.
- **Coordinate strings:** parse and format degrees, DMS, and degrees
  and decimal minutes, with hemisphere letters, ISO 6709, and error
  positions; formatting that carries (59.99996″ never prints as
  60.0″); refuse ambiguous order.
- **Geohash:** encode, decode, neighbors, bounding box, Redis's 52-bit
  integer form; a reference table cross-checked against several
  implementations.
- **Web Mercator tiles:** lat/lon to tile and pixel, tile bounds, Bing
  quadkeys.
- **Site:** the two-click map (haversine versus Karney, the Vincenty
  failure pair, geodesic versus rhumb versus straight), a DMS
  playground, geohash cells. And tours in each language, benchmarks
  against each language's usual libraries, as the other showcase
  libraries have.
- **Exact geodesics for large flattening:** the sixth-order series
  are round-off accurate for |f| up to about 1/50, but lose accuracy
  beyond (about 0.6 mm on Jupiter and 1 cm on Saturn in the tests).
  GeographicLib's `GeodesicExact`, with elliptic integrals, would fix
  that; or more series terms.
- **Speed:** the port computes every output every time; a mask of
  wanted outputs, as GeographicLib has, and fixed-size coefficient
  storage instead of list builders, would cut work. Measure first.

## Later phases

2. **Shapes and GeoJSON:** GeoJSON (RFC 7946) parse, validate, and
   format; point in polygon with an explicit edge model (planar,
   geodesic, rhumb); antimeridian boxes and cutting; winding;
   simplification; clipping; robust predicates.
3. **Cells:** Open Location Code, S2-compatible cell IDs,
   H3-compatible indexing, each with its official test data
   (implemented from published formats, not translated code, given
   the licenses).
4. **Projections and binary formats:** UTM, UPS, MGRS (Krüger series),
   WKT, WKB, EWKB, geodesic intersections, nearest point on a line.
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

1. Point in polygon's default edge model: none (always explicit), or
   planar, as GeoJSON reads?
2. S2 and H3 compatibility under Apache-2.0 OR MIT: clean-room from
   documents, or Apache-only modules?
3. hypot, cbrt, atanh, and Float64 bit casts: core additions, or
   library code as now?
4. Deterministic trigonometry: a std proposal later, or never?
5. The IAU body radii were transcribed from the 2015 report's tables;
   check them against the report itself (and any newer report) before
   1.0.
