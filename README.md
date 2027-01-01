# Geodessa

Geodesics and points on the Earth, the Moon, Mars, or any ellipsoid,
the same in every language. Geodessa solves distance and direction
problems by Charles Karney's algorithms, accurate to nanometers and
always converging, nearly antipodal points included, where Vincenty's
method fails. It's pure Temper, so C++, C#, Java, JavaScript, Lua,
Python, and Rust get the same results, checked on each against
Karney's own test set.

**Status: early; phase 1 of [the plan](docs/plan.md) is nearly done,
and phase 2 has begun.**
What works now: ellipsoids (WGS84, GRS80, other bodies, or any `a`
and `f`, oblate or prolate), geodetic ⇄ ECEF, local ENU, NED, and AER
frames, the classic sphere formulas, Karney's inverse and direct
geodesics with waypoints, reduced length, and area under a geodesic,
geodesic polygon areas and perimeters, rhumb lines, coordinate strings
(DMS and friends, and ISO 6709), UTM, UPS, and MGRS, geohashes (with
Redis's 52-bit scores, and boxes covered with cells),
Web Mercator tiles, GeoJSON read, checked, and written, and point in
polygon, bounding boxes, cutting at the antimeridian, and
simplification, with planar, geodesic, or rhumb edges, and clipping to
boxes, with planar edges. Geodessa stays
beta until Temper's translations reach 1.0, and the API will change.

## Example

In Temper:

```temper
let geod = wgs84.geodesic();
let jfk = new LatLon(40.6, -73.8);
let cdg = new LatLon(49.01666667, 2.55);

// JFK to Paris CDG: the distance and both azimuths.
let r = geod.inverse(jfk, cdg);
r.s12;    // 5853226.255… m
r.azi1;   // 53.47022…°, clockwise from north
r.azi2;   // 111.59367…°, on arrival

// Only the outputs needed, which saves time.
geod.withOutputs({ class: GeodesicOutputs, distance: true }).inverse(jfk, cdg).s12;

// Where 5,850 km at 53.5° leads: a point, ready to pass on.
let d = geod.direct(new LatLon(40.63972222, -73.77888889), 53.5, 5850.0e3);
d.point2; // 49.01467…, 2.56106…
geod.inverse(d.point2, cdg).s12;  // 839.13… m, still to go

// Wellington to Salamanca, where Vincenty's method doesn't converge.
let wellington = new LatLon(-(41.0 + 19.0 / 60.0), 174.0 + 49.0 / 60.0);
geod.inverse(wellington, new LatLon(40.0 + 58.0 / 60.0, -5.5)).s12;
// 19960543.857… m

// Five evenly spaced points along the way, ends included.
geod.waypoints(jfk, cdg, 5);

// Mars, and a local frame there: azimuth, elevation, and range.
let frame = iauMars.localFrame(new GeodeticPoint(18.65, 226.2, 0.0));
frame.toAer(new GeodeticPoint(18.7, 226.3, 1000.0));

// The sphere formulas, for comparison: up to about 0.5% off.
sphereEarth.distance(jfk, cdg);

// A polygon's area, any size, poles and antimeridian included:
// counterclockwise is positive.
geod.polygonArea([new LatLon(89.0, 0.0), new LatLon(89.0, 90.0),
  new LatLon(89.0, 180.0), new LatLon(89.0, 270.0)]).area;
// 24952305678.… m²

// The constant-heading (rhumb) line instead: longer, one azimuth.
let rh = wgs84.rhumb().inverse(jfk, cdg);
rh.azi12;  // 81.17394…°
rh.s12;    // 6095917.16… m

// Coordinate strings, both ways; hemispheres decide the order.
formatLatitude(40.446195, dmsSeconds, 1);   // "40°26′46.3″N"
parseLatLon("N40 26.767 W79 58.933");       // 40.44611…, -79.98221…

// ISO 6709, as photo and video metadata write it.
formatIso6709(cdg, dmsSeconds, 0);          // "+490100+0023300/"
parseIso6709("+27.5916+086.5640+8850CRSWGS_84/").height;  // 8850.0

// UTM (or UPS near the poles) and MGRS, by NGA's rules, Norway's and
// Svalbard's zones included.
let utm = toUtmUps(new LatLon(33.3, 44.4));
utm.utmUps;       // zone 38, northern, 444140.544… E, 3684706.355… N
utm.convergence;  // -0.32942…°, and utm.scale 0.99963…
toMgrs(new LatLon(33.3, 44.4), 5);                    // "38SMB4414084706"
fromUtmUps(parseMgrs("38SMB4488").utmUps).point;      // 33.33423…, 44.40362…

// Geohashes, Redis's scores, boxes covered with cells, and map tiles.
geohashEncode(new LatLon(57.64911, 10.40744), 11);        // "u4pruydqqvj"
geohashRedisEncode(new LatLon(38.115556, 13.361389));     // 3479099956230698, as GEOADD
let soho = new LatLonBounds(new LatLon(51.51, -0.14), new LatLon(51.52, -0.13));
geohashCover(soho, geohashCoverLength(soho, 16), 16);
// ["gcpvhc", "gcpvhf", "gcpvj1", "gcpvj4"], length 6; 7 needs more
latLonToTile(new LatLon(51.5074, -0.1278), 15).quadkey(); // "031313131130100"

// GeoJSON, longitude first in the text but never in Temper, checked
// against RFC 7946 with the path of any problem.
let zone = parseGeoJson(
  "{\"type\":\"Polygon\",\"coordinates\":[[[0,0],[90,0],[90,60],[0,60],[0,0]]]}",
) as Polygon;
zone.rings[0][1].point;   // 0.0, 90.0
formatGeoJson(zone);      // {"type":"Polygon","coordinates":[[[0.0,0.0],[90.0,0.0],…
parseGeoJson("{\"type\":\"Point\",\"coordinates\":[0,95]}");
// InvalidGeoJson: latitude must be in [-90, 90] at $['coordinates'][1]

// Point in polygon, edges named: planar, as GeoJSON reads them, or
// geodesics or rhumb lines, which may cross the antimeridian and go
// around a pole. The top edge runs along 60°N, or north of it.
let p = new LatLon(61.0, 45.0);
zone.locate(p, planarEdges);                              // pointOutside
zone.locate(p, new GeodesicEdgeModel(wgs84.geodesic()));  // pointInside: passes 67.8°N
zone.contains(new LatLon(60.0, 45.0), new RhumbEdgeModel(wgs84.rhumb()));  // true, on it

// Bounding boxes, by edge model too, across the antimeridian when
// that's narrower; and shapes cut there, as RFC 7946 asks.
geoJsonBounds(zone, new GeodesicEdgeModel(wgs84.geodesic()));  // 0°N 0°E to 67.8°N 90°E
let ferry = parseGeoJson("{\"type\":\"LineString\",\"coordinates\":[[170,45],[-170,45]]}");
geoJsonBounds(ferry, planarEdges, true);     // 45°N 170°E to 45°N 170°W
formatGeoJson(cutGeoJsonAtAntimeridian(ferry, planarEdges));
// {"type":"MultiLineString","coordinates":[[[170.0,45.0],[180.0,45.0]],[[-180.0,45.0],[-170.0,45.0]]]}

// Simplified within 100 m along the ground; and clipped to a box.
let path = parseGeoJson("{\"type\":\"LineString\",\"coordinates\":[[0,0],[1,0.0001],[2,0],[2,1]]}");
formatGeoJson(simplifyGeoJson(path, 100.0, new GeodesicEdgeModel(wgs84.geodesic())));
// {"type":"LineString","coordinates":[[0.0,0.0],[2.0,0.0],[2.0,1.0]]}
let box = new BoundingBox(new LatLon(30.0, 45.0), new LatLon(90.0, 180.0));
formatGeoJson(clipGeoJson(zone, box, planarEdges));
// {"type":"Polygon","coordinates":[[[90.0,30.0],[90.0,60.0],[45.0,60.0],[45.0,30.0],[90.0,30.0]]]}
```

Points are objects, `LatLon` (or `GeodeticPoint`, with a height),
never loose numbers, so latitude and longitude can't trade places, and
results hold points too, ready to pass on. Inside a point, and in
coordinate strings without hemisphere letters (`parseLatLon`), latitude
comes first; longitude comes first only where a format says so:
`parseLonLat`, and tiles' x and y. Angles are in degrees, and lengths
in meters.
Parsing and other bad input throw a `GeodessaError` with a message (and,
for coordinate strings, the position of the problem).
`Ellipsoid.fromFlattening(a, f)`, `Ellipsoid.fromAxes(a, b)`, and
`Ellipsoid.sphere(r)` make other ellipsoids, or throw an
`InvalidEllipsoid` (a `GeodessaError`) for a radius that isn't finite
and positive. UTM and UPS throw an `InvalidUtmUps` for points or
coordinates beyond their zone's limits, and MGRS an `InvalidMgrs`
saying what's wrong with a string. `toUtmUps` takes an optional zone:
`standardZone` (the default), a zone from 1 to 60 to force one,
`upsZone`, or `standardUtmZone` for UTM even near the poles.
`wgs84.transverseMercator(k0)` and `wgs84.polarStereographic(k0)` give
the projections themselves, on any ellipsoid.

GeoJSON ([src/geojson.temper.md](src/geojson.temper.md)):
`parseGeoJson` reads text, and `geoJsonFromTree` a std/json tree, into
`Point`, `MultiPoint`, `LineString`, `MultiLineString`, `Polygon`,
`MultiPolygon`, `GeometryCollection`, `Feature`, or
`FeatureCollection`, whose positions are `Position`s, a `LatLon` and
an optional altitude. Every rule of RFC 7946 a parser can check is
checked (types, positions, closed rings, bounding boxes, members that
belong to other kinds of objects), and a problem throws an
`InvalidGeoJson` with the JSON path of the value at fault. Foreign
members are kept, in order. `formatGeoJson` and `geoJsonToTree` check
the same rules and write the same bytes on every backend, round trips
included. Windings the other way from RFC 7946's right-hand rule are
reported (`geoJsonWindingProblems`) and fixed on request
(`rewindGeoJson`), not refused, as RFC 7946 asks, and so are holes not
inside their exterior ring (`geoJsonHoleProblems`).

Point in polygon ([src/point-in-polygon.temper.md](src/point-in-polygon.temper.md)):
`Polygon.locate` and `MultiPolygon.locate` give `pointInside`,
`pointOutside`, or `pointOnBoundary`, and `contains` counts the
boundary in, always for a named edge model: `planarEdges`, straight in
longitude and latitude as RFC 7946 says GeoJSON's edges are, or
`GeodesicEdgeModel` and `RhumbEdgeModel` on any ellipsoid, which wrap
across the antimeridian and around the poles (by the right-hand rule
for a ring around a pole). Holes, vertices, and rays through vertices are
handled, and what counts as on an edge is documented there. Planar
edges are decided exactly, by Shewchuk's adaptive orientation test
([src/orientation.temper.md](src/orientation.temper.md)), so a point
within rounding of an edge is inside, outside, or on it as it truly
is, on every backend alike; windings, clipping, and simplification's
planar tests use it too.

Bounding boxes ([src/bounds.temper.md](src/bounds.temper.md)):
`geoJsonBounds` for any GeoJSON object, and `pathBounds` for lists of
`LatLon`s (Geodessa's polygons and lines), give a `BoundingBox`, for a
named edge model: planar boxes are the positions' extremes, geodesic
ones take in each edge's bulge toward the pole, and rhumb ones need
only the ends. A polygon around a pole reaches it, all the way round.
With `acrossAntimeridian`, the box crosses the antimeridian whenever
that's narrower, as RFC 7946 writes boxes.

Cutting at the antimeridian ([src/antimeridian.temper.md](src/antimeridian.temper.md)):
`cutGeoJsonAtAntimeridian` splits lines and polygons that cross ±180
into multilines and multipolygons, as RFC 7946 asks, crossing where
each edge model's edge does; holes stay holes, and polygons around a
pole are closed along the antimeridian to it. What's cut stays cut.

Simplification ([src/simplify.temper.md](src/simplify.temper.md)):
`simplifyGeoJson` for any GeoJSON object, and `simplifyPath` for lists
of `LatLon`s, drop positions by Douglas and Peucker's algorithm, within
a tolerance in meters along the ground for geodesic and rhumb edges
(degrees, in the plane, for planar ones). Lines keep their ends, and
rings close and keep four positions or more; each line and ring is
simplified alone, so a large tolerance can make rings cross.

Clipping ([src/clip.temper.md](src/clip.temper.md)): `clipGeoJson`
keeps the part of any GeoJSON object in a `BoundingBox`, across the
antimeridian too, with planar edges: lines in pieces, and polygons as
the pieces of their area, holes cut into notches where the box crosses
them. Geodesic and rhumb edges aren't supported yet.

## Accuracy

On a 1,000-geodesic sample of Karney's test set (all nine of its
groups: random, nearly antipodal, short, near the poles, nearly
meridional and equatorial, and between and near vertices), every
backend gives the same largest errors:

| | Largest error |
|---|---|
| Inverse distance | 7 nm |
| Inverse azimuths (× reduced length) | 3 nm |
| Direct position | 7 nm |
| Direct azimuth (× reduced length) | 9 nm |
| Reduced length | 6 nm |
| Area under the geodesic | 1.8 m² of up to 2.5 × 10¹⁴ m² |

The one exception is the area for geodesics with ends near opposite
poles, off by up to 1,600 m², exactly as GeographicLib's own Python
version gives on the same lines.

On other bodies, against geodesics computed independently by
numerical integration: a few nanometers on Mercury, Mars, and prolate
ellipsoids to f = -1/50. The series are of sixth order in the
flattening, so on Jupiter (f ≈ 1/15) the error is about 0.6 mm and on
Saturn (f ≈ 1/10) about 1 cm; an exact method for large flattening is
in the plan.

Polygons pass all of GeographicLib's Planimeter cases. Rhumb lines,
computed with elliptic integrals rather than series, are exact for any
flattening: against rhumb lines found by numerical integration on
WGS84, Saturn, an ellipsoid with f = 1/2, and prolate ones to f = -1,
the largest errors are 11 nm in length, 9 nm in azimuth (times
the length), and 12 nm in the direct problem's end point, scaled to
the Earth's size. Geohashes and tiles are exact integers and dyadic
bounds, the same on every backend.

UTM and UPS, against cases computed independently in 50-digit
arithmetic (the transverse Mercator as the meridian distance continued
analytically, polar stereographic in closed form): the largest errors
are 2 nm forward and 3 nm back within UTM zones, 2 nm out to 3,900 km
from the central meridian, and 2 nm for UPS, with convergences to
10⁻¹³° and scales to 10⁻¹⁵. Krüger's sixth-order series lose accuracy
as `n⁷` for larger flattening: 6 nm at f = 1/100, 0.7 µm at 1/50. MGRS
strings match NGA's lettering at every precision, from the grid zone
to 1 µm, and each band accepts exactly the 100 km squares it reaches.

Geodetic to ECEF and back round-trips to 10⁻¹² degrees and 10 nm in
height, from below the surface to beyond geostationary orbit, on the
Earth, Mars, the Moon, Jupiter, and a prolate ellipsoid.

## Ellipsoids

`wgs84` and `grs80` from their defining constants, and, from the IAU
Working Group on Cartographic Coordinates and Rotational Elements'
2015 report (Archinal et al., 2018), `iauSun`, `iauMercury`,
`iauVenus`, `iauEarth`, `iauMoon`, `iauMars`, `iauJupiter`,
`iauSaturn`, `iauUranus`, `iauNeptune`, and `iauPluto`, as spheres
where the report gives spheres. See
[src/ellipsoid.temper.md](src/ellipsoid.temper.md).

## Tests

- **Karney's test set** for geodesics (Zenodo, CC0): every 500th line
  of each group, vendored in
  [tests/geodtest](tests/geodtest/GeodTest-sample.dat), and turned into
  Temper by `scripts/geodtest.py`.
- **Karney's transverse Mercator test set** (Zenodo, CC0): 330 of its
  points, from the exact projection, vendored in
  [tests/tmcoords](tests/tmcoords/TMcoords-sample.dat) and turned into
  Temper by `scripts/tmcoords.py`, with the series' errors measured by
  distance from the central meridian, out to 90°.
- **GeographicLib's own cases** (MIT): its twenty test geodesics with
  every output, and its `GeodSolve` regressions (prolate and very
  flattened ellipsoids, poles, the equator, NaN, tiny lines).
- **Other bodies**, by numerical integration in `scripts/bodies.py`,
  which agrees with Karney's test set to 17 nm on WGS84.
- **GeographicLib's Planimeter cases** (MIT) for polygons: around and
  across the poles, at the antimeridian, circling a pole several times,
  reversed and unsigned areas, tentative points and edges.
- **Rhumb lines** by numerical integration in `scripts/rhumb.py`, on
  five ellipsoids, and lines through the poles.
- **Geohashes** from an independent Python implementation in
  `scripts/geohash.py` (bounds, neighbors, Redis's 52-bit scores by
  Redis's arithmetic, and covers from cell indexes), with Wikipedia's
  and Redis's published examples (GEOADD's scores, GEOPOS's positions,
  and GEOHASH's strings for Palermo and Catania), and Redis's own
  results, from its geohash.c compiled and run, for its tests' points.
- **Tiles** from the OpenStreetMap wiki's formula and Microsoft's
  quadkey example.
- **Coordinate strings** against GeographicLib's own DMS code (its
  JavaScript package, MIT), by `scripts/js/dms.mjs`: about 1,100
  angles formatted (every kind, style, and precision, exact ties,
  carries, signed zeros, and tiny and huge values), 333 strings and 148
  pairs parsed (NaN and infinities among them), with Geodessa's
  deliberate differences marked and explained. ISO 6709 strings by
  hand: Wikipedia's examples, every form with heights and CRSs, the
  time zone database's and QuickTime's variants, errors with their
  positions, and round trips.
- **UTM, UPS, and MGRS** by `scripts/utm.py`, from first principles
  in 50-digit decimal arithmetic: about 550 transverse Mercator points
  (WGS84 and f = 1/100), 130 polar stereographic, 190 standard-zone
  points (zone and band edges, Norway, Svalbard, 80° S and 84° N, the
  poles, the antimeridian), 780 MGRS strings, and the rows each band
  reaches in each column; GeographicLib's Python package has no
  projections, so none of these come from it. Then GeographicLib's own
  cases (MIT): its `GeoConvert` and `TransverseMercatorProj`
  regressions, its documented examples, and its `MGRS::Check`.
- **GeoJSON** by RFC 7946's own examples (IETF Trust, BSD), parsed,
  formatted, and parsed again, and about 60 hand-written invalid
  objects, each with its message and path; numbers checked to be
  written the same on every backend.
- **Point in polygon** by `scripts/pip.py`: 1,140 points in 36
  polygons, planar ones in exact rational arithmetic with a ray east
  (Geodessa's goes north), geodesic and rhumb ones on a sphere by
  vector algebra and Mercator coordinates, near the poles and across the
  antimeridian; and hand-written cases (rays through vertices, holes,
  polar caps, rings through a pole) and points a meter either side of
  each edge of geodesic polygons on WGS84.
- **Exact orientation** by `scripts/orientation.py`, in exact rational
  arithmetic: 12,288 points in grids a few ulps apart near lines
  (Kettner and others' classroom examples), 160 triples near or on
  lines, and, within rounding of edges, 321 points in polygons, 90
  ring windings, 120 points on segments, 150 segments clipped near box
  corners and sides, and 60 holes near their exterior ring, where
  plain floating point gets a quarter of the grid and many of the rest
  wrong.
- **Bounding boxes and antimeridian cuts** by `scripts/antimeridian.py`:
  108 boxes (planar exactly; geodesic ones on a sphere by vector
  algebra, rhumb ones from first principles, longitudes by trying every
  edge's start as the west side), 36 crossing latitudes (exact
  rationals, great circle planes, and Mercator coordinates), and 18
  rings cut, some around a pole, with 450 points each must still hold
  or not; and RFC 7946's antimeridian and box examples, with
  hand-written cases (both directions, vertices on ±180, several
  crossings, holes cut and not, polar caps and bands).
- Hand-written tests for the math helpers, frames, and sphere formulas.

## Development

Written with Claude Code and Opus 5.5.

Run tests with [Temper](https://temperlang.dev/), on the interpreter
while working:

    temper test

Or on every backend:

    temper test -b cpp -b csharp -b java -b js -b lua -b py -b rust

After changing the sample or the scripts, regenerate the test cases
(the full test set, GeodTest.dat, comes from Zenodo,
doi:10.5281/zenodo.32156, and TMcoords.dat, which `sample` downloads
if it's missing, doi:10.5281/zenodo.32470):

    uv run scripts/geodtest.py [sample GeodTest.dat]
    uv run scripts/tmcoords.py [sample TMcoords.dat]
    uv run scripts/bodies.py
    uv run scripts/rhumb.py
    uv run scripts/geohash.py
    uv run scripts/utm.py
    uv run scripts/pip.py
    uv run scripts/antimeridian.py
    uv run scripts/simplify.py
    uv run scripts/clip.py
    uv run scripts/orientation.py
    npm ci --prefix scripts/js && node scripts/js/dms.mjs

The tour in [demos/](demos/README.md), the same small program in every
language, must print the same text in all of them:

    uv run demos/run.py [LANGUAGE ...]

The project site, in `site/` (a live globe, the tours, a coastline to
simplify and clip, and the benchmarks), builds from Geodessa's JavaScript output, and checks the
globe's numbers against the tour's transcript; see `site/build.py`. Its
coastlines are Natural Earth's (public domain), packed by
`uv run scripts/coastlines.py`:

    npm ci --prefix site && temper build -b js && uv run site/build.py

The repo's uv project (`pyproject.toml`) holds the scripts'
development dependencies: GeographicLib's Python package, only as a
reference to compare against, never a dependency of the library;
`scripts/js/` holds its JavaScript DMS package likewise, and
[bench/](bench/README.md) the speed comparisons.

Source files in `src/` are literate Markdown: `math.temper.md` has the
math helpers, `ellipsoid.temper.md` the ellipsoids, `frames.temper.md`
ECEF and the local frames, `sphere.temper.md` the sphere formulas,
`geodesic.temper.md` Karney's geodesics, `polygon.temper.md` polygons,
`rhumb.temper.md` rhumb lines, `dms.temper.md` coordinate strings,
`iso6709.temper.md` ISO 6709 strings,
`transverse-mercator.temper.md` and `polar-stereographic.temper.md`
the projections, `utm.temper.md` UTM and UPS, `mgrs.temper.md` MGRS,
`geohash.temper.md` geohashes, `geohash-redis.temper.md` Redis's
form of them, `geohash-cover.temper.md` covering boxes with them, and
`tiles.temper.md` Web Mercator
tiles. Each ends with tests of its own code. `geodtest.temper.md` checks
geodesics against Karney's test set, `tmcoords.temper.md` the
transverse Mercator projection against his test data, and
`*-cases.temper.md` are generated.

A manual check, not in CI since it needs the network and a C++
compiler, compares Geodessa's projections, UTM, UPS, and MGRS with
GeographicLib's own C++, fetched at a pinned commit (never vendored)
and built with g++, on thousands of random and edge-case inputs; see
`scripts/geographiclib/check.py`:

    uv run scripts/geographiclib/check.py [--seed N]

CI ([test.yml](.github/workflows/test.yml)) runs the tests on every
backend, and on Lua 5.1 and LuaJIT, with Temper's compiler built from
a pinned commit, runs the tours, checks the generated cases are
current, and builds and publishes the site.

## License

Apache-2.0 OR MIT, at your option; see [COPYRIGHT](COPYRIGHT).
GeographicLib's code and cases are MIT, Karney's test sets CC0, and the
site's coastlines from Natural Earth, public domain; see
[NOTICE](NOTICE).
