# UTM and UPS

The Universal Transverse Mercator and Universal Polar Stereographic
systems on WGS84, by GeographicLib's `UTMUPS` rules (Charles Karney,
MIT; see NOTICE), which follow NGA's standard (NGA.SIG.0012_2.0.0_UTMUPS):

- **UTM** covers 80° S to 84° N in sixty zones, each 6° wide from
  180° W, by the [transverse Mercator](transverse-mercator.temper.md)
  with scale 0.9996 on the zone's central meridian, a false easting of
  500 km, and a false northing of 10,000 km in the southern
  hemisphere. Two exceptions widen zones: Norway's 32V (3° E to 12° E,
  56° N to 64° N, taking from 31V), and Svalbard's 31X, 33X, 35X, and
  37X (72° N to 84° N, 9° or 12° wide, with no 32X, 34X, or 36X).
- **UPS** covers the poles beyond, by the
  [polar stereographic](polar-stereographic.temper.md) with scale
  0.994 at the pole and false easting and northing of 2,000 km.

The hemisphere is the latitude's sign, so -0.0 is south (northing
10,000 km on the equator).

A point's coordinates can also be given in a zone other than its
standard one (a forced zone), as long as they stay within the limits,
100 km beyond the MGRS ones, as GeographicLib's: UTM eastings 0 to
1,000 km, and northings -9,100 to 9,600 km in the north and 900 to
19,600 km in the south (so a point near the equator can be given in
either hemisphere's terms); UPS eastings and northings 1,200 to 2,800
km in the north and 700 to 3,300 km in the south.

    export class InvalidUtmUps(public message: String) extends GeodessaError {
      public toString(): String { message }
    }

A zone and hemisphere, and the easting and northing in meters. Zones
are 1 to 60 for UTM, and 0 for UPS.

    export @data class UtmUpsPoint(
      public zone: Int,
      public northern: Boolean,
      public easting: Float64,
      public northing: Float64,
    ) {}

A point both ways, with the meridian convergence (degrees clockwise
from true north to grid north) and the scale there.

    export @data class UtmUpsResult(
      public point: LatLon,
      public utmUps: UtmUpsPoint,
      public convergence: Float64,
      public scale: Float64,
    ) {}

## Zones

Zone choices besides 1 to 60: the standard zone, the standard UTM zone
even beyond 80° S and 84° N, or UPS (zone 0), as GeographicLib's
`STANDARD`, `UTM`, and `UPS`.

    export let standardZone = -1;
    export let standardUtmZone = -2;
    export let upsZone = 0;

The zone for a point: `zone` itself for 0 to 60, or the standard one.

    export let utmUpsZone(point: LatLon, zone: Int = standardZone): Int throws GeodessaError {
      if (zone < standardUtmZone || zone > 60) {
        throw new InvalidUtmUps("zone must be -2 to 60");
      }
      if (zone >= upsZone) { return zone; }
      if (!(point.lat.abs() <= 90.0) || !isFinite(point.lon)) {
        throw new InvalidUtmUps("latitude must be in [-90, 90] and longitude finite");
      }
      let lat = point.lat;
      if (zone == standardUtmZone || (lat >= -80.0 && lat < 84.0)) {
        var ilon = angNormalize(point.lon).floor().toInt32Unsafe();
        if (ilon == 180) { ilon = -180; }
        var z = (ilon + 186) / 6;
        let band = latitudeBand(lat);
        if (band == 7 && z == 31 && ilon >= 3) {
          // Norway.
          z = 32;
        } else if (band == 9 && ilon >= 0 && ilon < 42) {
          // Svalbard.
          z = 2 * ((ilon + 183) / 12) + 1;
        }
        z
      } else {
        upsZone
      }
    }

The central meridian of UTM zone `zone`.

    export let utmCentralMeridian(zone: Int): Float64 { (6 * zone - 183).toFloat64() }

The latitude band's index, -10 for C (80° S to 72° S) to 9 for X
(72° N to 84° N), clamped beyond.

    let latitudeBand(lat: Float64): Int {
      let ilat = lat.floor().max(-90.0).toInt32Unsafe();
      ((ilat + 80) / 8 - 10).max(-10).min(9)
    }

## Limits

Indexes of 100 km squares, as GeographicLib's `MGRS` constants.

    let tile = 100000.0;
    let minUtmCol = 1;
    let maxUtmCol = 9;
    let minUtmSouthRow = 10;
    let maxUtmSouthRow = 100;
    let minUtmNorthRow = 0;
    let maxUtmNorthRow = 95;
    let minUpsSouth = 8;
    let maxUpsSouth = 32;
    let minUpsNorth = 13;
    let maxUpsNorth = 27;
    let upsFalse = 20;
    let utmFalseEasting = 5;

    let falseEasting(utm: Boolean): Float64 {
      if (utm) { utmFalseEasting.toFloat64() * tile } else { upsFalse.toFloat64() * tile }
    }

    let falseNorthing(utm: Boolean, northern: Boolean): Float64 {
      if (!utm) { upsFalse.toFloat64() * tile } else if (northern) { 0.0 } else { maxUtmSouthRow.toFloat64() * tile }
    }

Whether coordinates are within the limits, the MGRS ones or 100 km
beyond, or the empty string; else what's wrong. The limits are closed,
and NaN fails (GeographicLib lets NaN through, giving NaN back, and
`INVALID` for MGRS).

    let limitsError(utm: Boolean, northern: Boolean, x: Float64, y: Float64, mgrs: Boolean): String {
      let slop = if (mgrs) { 0.0 } else { tile };
      var minX = 0;
      var maxX = 0;
      var minY = 0;
      var maxY = 0;
      if (!utm) {
        minX = if (northern) { minUpsNorth } else { minUpsSouth };
        maxX = if (northern) { maxUpsNorth } else { maxUpsSouth };
        minY = minX;
        maxY = maxX;
      } else {
        minX = minUtmCol;
        maxX = maxUtmCol;
        minY = if (northern) { minUtmNorthRow + minUtmSouthRow - maxUtmSouthRow } else { minUtmSouthRow };
        maxY = if (northern) { maxUtmNorthRow } else { maxUtmSouthRow + maxUtmNorthRow - minUtmNorthRow };
      }
      let prefix = if (mgrs) { "MGRS " } else { "" };
      let kind = if (utm) { "UTM" } else { "UPS" };
      let side = if (northern) { "north" } else { "south" };
      let system = "${prefix}${kind} ${side}";
      if (!(x >= minX.toFloat64() * tile - slop && x <= maxX.toFloat64() * tile + slop)) {
        return "easting out of range for ${system}";
      }
      if (!(y >= minY.toFloat64() * tile - slop && y <= maxY.toFloat64() * tile + slop)) {
        return "northing out of range for ${system}";
      }
      ""
    }

## Projecting

    let utmProjection: TransverseMercator = wgs84.transverseMercator(0.9996) orelse panic();
    let upsProjection: PolarStereographic = wgs84.polarStereographic(0.994) orelse panic();

A point to UTM or UPS, in its standard zone, or in `zone` (0 for UPS,
1 to 60, or `standardUtmZone`). Throws an `InvalidUtmUps` for a
latitude outside [-90, 90], a longitude that isn't finite, a zone
outside -2 to 60, UPS more than 20° from its pole, a UTM zone more
than 60° away, or coordinates beyond the limits above.

    export let toUtmUps(point: LatLon, zone: Int = standardZone): UtmUpsResult throws GeodessaError {
      try projectUtmUps(point, zone, false)
    }

    let projectUtmUps(point: LatLon, zone: Int, mgrs: Boolean): UtmUpsResult throws GeodessaError {
      let z = try utmUpsZone(point, zone);
      if (!(point.lat.abs() <= 90.0) || !isFinite(point.lon)) {
        throw new InvalidUtmUps("latitude must be in [-90, 90] and longitude finite");
      }
      let northern = !signBit(point.lat);
      let utm = z != upsZone;
      let lon0 = if (utm) { utmCentralMeridian(z) } else { 0.0 };
      if (utm && !(angDiff(lon0, point.lon).s.abs() <= 60.0)) {
        throw new InvalidUtmUps("longitude more than 60° from the center of UTM zone ${z.toString()}");
      }
      if (!utm && point.lat.abs() < 70.0) {
        throw new InvalidUtmUps("latitude more than 20° from the pole for UPS");
      }
      let projected = if (utm) { utmProjection.forward(lon0, point) } else { upsProjection.forward(northern, point) };
      let x = projected.map.x + falseEasting(utm);
      let y = projected.map.y + falseNorthing(utm, northern);
      let problem = limitsError(utm, northern, x, y, mgrs);
      if (problem != "") {
        let where = if (utm) { "UTM zone ${z.toString()}" } else { "UPS" };
        throw new InvalidUtmUps("point out of bounds for ${where}: ${problem}");
      }
      new UtmUpsResult(point, new UtmUpsPoint(z, northern, x, y), projected.convergence, projected.scale)
    }

UTM or UPS coordinates to the point, its longitude in [-180, 180].
Throws an `InvalidUtmUps` for a zone outside 0 to 60, or coordinates
beyond the limits above (NaN among them).

    export let fromUtmUps(p: UtmUpsPoint): UtmUpsResult throws GeodessaError {
      try unprojectUtmUps(p, false)
    }

    let unprojectUtmUps(p: UtmUpsPoint, mgrs: Boolean): UtmUpsResult throws GeodessaError {
      if (p.zone < 0 || p.zone > 60) {
        throw new InvalidUtmUps("zone must be 0 to 60");
      }
      let utm = p.zone != upsZone;
      let problem = limitsError(utm, p.northern, p.easting, p.northing, mgrs);
      if (problem != "") { throw new InvalidUtmUps(problem); }
      let map = new MapPoint(p.easting - falseEasting(utm), p.northing - falseNorthing(utm, p.northern));
      let r = if (utm) {
        utmProjection.reverse(utmCentralMeridian(p.zone), map)
      } else {
        upsProjection.reverse(p.northern, map)
      };
      new UtmUpsResult(r.point, p, r.convergence, r.scale)
    }

## Tests

Against [reference cases](utm-cases.temper.md): the zone and
hemisphere exactly, and positions, both ways, to 10 nm.

    test("UTM and UPS against reference cases") {
      var forward = 0.0;
      var reverse = 0.0;
      var convergence = 0.0;
      var scale = 0.0;
      for (let v of utmUpsCases) {
        let point = new LatLon(v[0], v[1]);
        let r = toUtmUps(point) orelse panic();
        let u = r.utmUps;
        assert(u.zone.toFloat64() == v[2] && u.northern == (v[3] == 1.0)) {
          "${v[0].toString()} ${v[1].toString()}: zone ${u.zone.toString()} ${u.northern.toString()}"
        }
        forward = forward.max(hypot(u.easting - v[4], u.northing - v[5]));
        convergence = convergence.max(angDiff(r.convergence, v[6]).s.abs());
        scale = scale.max((r.scale - v[7]).abs());
        let back = fromUtmUps(new UtmUpsPoint(u.zone, u.northern, v[4], v[5])) orelse panic();
        let lon = if (v[0].abs() == 90.0) { back.point.lon } else { v[1] };
        reverse = reverse.max(groundError(wgs84, back.point, v[0], lon));
      }
      let summary = "UTM/UPS (${utmUpsCases.length.toString()}): forward ${nm(forward)} nm, reverse ${nm(reverse)} nm, convergence ${convergence.toString()}°, scale ${scale.toString()}";
      console.log(summary);
      assert(forward < 10.0e-9 && reverse < 10.0e-9 && convergence < 1.0e-11 && scale < 1.0e-14) { summary }
    }

    let zoneOf(lat: Float64, lon: Float64): Int { utmUpsZone(new LatLon(lat, lon)) orelse panic() }

    test("standard zones: edges, Norway, Svalbard, the limits") {
      assert(zoneOf(0.0, -180.0) == 1 && zoneOf(0.0, 180.0) == 1 && zoneOf(0.0, 179.999) == 60);
      assert(zoneOf(0.0, 0.0) == 31 && zoneOf(0.0, -0.000001) == 30);
      assert(zoneOf(0.0, 360.0) == 31 && zoneOf(0.0, -354.0) == 32);
      // Norway's 32V.
      assert(zoneOf(56.0, 3.0) == 32 && zoneOf(55.9999, 3.0) == 31 && zoneOf(64.0, 3.0) == 31);
      assert(zoneOf(60.0, 2.9999) == 31 && zoneOf(60.0, 11.9999) == 32 && zoneOf(60.0, 12.0) == 33);
      // Svalbard: 31X, 33X, 35X, 37X.
      assert(zoneOf(72.0, 8.9999) == 31 && zoneOf(72.0, 9.0) == 33 && zoneOf(80.0, 20.9999) == 33);
      assert(zoneOf(80.0, 21.0) == 35 && zoneOf(80.0, 33.0) == 37 && zoneOf(80.0, 41.9999) == 37);
      assert(zoneOf(80.0, 42.0) == 38 && zoneOf(80.0, -0.0001) == 30 && zoneOf(71.9999, 8.0) == 32);
      // UTM from 80 S to 84 N, then UPS.
      assert(zoneOf(-80.0, 0.0) == 31 && zoneOf(-80.0001, 0.0) == 0);
      assert(zoneOf(83.9999, 0.0) == 31 && zoneOf(84.0, 0.0) == 0 && zoneOf(90.0, 0.0) == 0);
      // The standard UTM zone anywhere, and forced zones.
      assert((utmUpsZone(new LatLon(89.0, 15.0), standardUtmZone) orelse panic()) == 33);
      assert((utmUpsZone(new LatLon(-85.0, 0.0), standardUtmZone) orelse panic()) == 31);
      assert((utmUpsZone(new LatLon(45.0, 0.0), 30) orelse panic()) == 30);
      assert(utmCentralMeridian(1) == -177.0 && utmCentralMeridian(60) == 177.0);
    }

    let utmError(lat: Float64, lon: Float64, zone: Int): String {
      do { toUtmUps(new LatLon(lat, lon), zone); "ok" } catch (e) { e.message }
    }

    let reverseError(zone: Int, northern: Boolean, x: Float64, y: Float64): String {
      do { fromUtmUps(new UtmUpsPoint(zone, northern, x, y)); "ok" } catch (e) { e.message }
    }

    test("forced zones and what throws") {
      // A neighboring zone, and the forced UTM zone near a pole.
      let forced = toUtmUps(new LatLon(45.0, 2.9), 30) orelse panic();
      assert(forced.utmUps.zone == 30 && forced.utmUps.easting > 900000.0);
      let back = fromUtmUps(forced.utmUps) orelse panic();
      assert((back.point.lat - 45.0).abs() < 1.0e-12 && (back.point.lon - 2.9).abs() < 1.0e-12);
      assert(utmError(85.0, 15.0, standardUtmZone) == "ok");
      assert(utmError(83.0, 15.0, upsZone) == "ok");
      // Too far for the zone, or the pole.
      assert(utmError(45.0, 9.0, 30) == "point out of bounds for UTM zone 30: easting out of range for UTM north");
      assert(utmError(0.0, 100.0, 30) == "longitude more than 60° from the center of UTM zone 30");
      assert(utmError(60.0, 0.0, upsZone) == "latitude more than 20° from the pole for UPS");
      assert(utmError(71.0, 0.0, upsZone) == "point out of bounds for UPS: northing out of range for UPS north");
      assert(utmError(91.0, 0.0, standardZone) == "latitude must be in [-90, 90] and longitude finite");
      assert(utmError(NaN, 0.0, standardZone) == "latitude must be in [-90, 90] and longitude finite");
      assert(utmError(0.0, Infinity, standardZone) == "latitude must be in [-90, 90] and longitude finite");
      assert(utmError(0.0, 0.0, 61) == "zone must be -2 to 60");
      assert(utmError(0.0, 0.0, -3) == "zone must be -2 to 60");
      // Reverse limits: 100 km beyond MGRS's, closed.
      assert(reverseError(31, true, 0.0, -9100000.0) == "ok");
      assert(reverseError(31, true, 500000.0, -9100000.001) == "northing out of range for UTM north");
      assert(reverseError(31, false, 500000.0, 19600000.0) == "ok");
      assert(reverseError(31, true, -0.001, 0.0) == "easting out of range for UTM north");
      assert(reverseError(31, true, 500000.0, 9600000.001) == "northing out of range for UTM north");
      assert(reverseError(31, false, 500000.0, 899999.0) == "northing out of range for UTM south");
      assert(reverseError(0, true, 1200000.0, 2800000.0) == "ok");
      assert(reverseError(0, false, 3300000.1, 2000000.0) == "easting out of range for UPS south");
      assert(reverseError(61, true, 500000.0, 0.0) == "zone must be 0 to 60");
      assert(reverseError(31, true, NaN, 0.0) == "easting out of range for UTM north");
    }

GeographicLib's own checks: its `MGRS::Check`, which makes sure the
limits cover what MGRS needs (UTM's past 84° N and 80° S, UPS's past
them the other way, no gap at Norway's or Svalbard's zones, the
equator's squares, and the latitude band of each square at a band's
edge in zone 38); its `GeoConvert` regression for UPS at 86° N; and
its `example-UTMUPS.cpp` (Baghdad), as its C++ (commit 0291773) gives
it.

    let latOf(zone: Int, northern: Boolean, x: Float64, y: Float64): LatLon {
      (fromUtmUps(new UtmUpsPoint(zone, northern, x, y)) orelse panic()).point
    }

    test("UTM and UPS: GeographicLib's checks and example") {
      assert(latOf(31, true, 1.0 * tile, 0.0).lon < 0.0);
      assert(latOf(31, true, 1.0 * tile, 95.0 * tile).lat > 84.0);
      assert(latOf(31, false, 1.0 * tile, 10.0 * tile).lat < -80.0);
      assert((toUtmUps(new LatLon(56.0, 3.0), 32) orelse panic()).utmUps.easting > 1.0 * tile);
      assert((toUtmUps(new LatLon(72.0, 21.0), 35) orelse panic()).utmUps.easting > 1.0 * tile);
      assert(latOf(0, true, 20.0 * tile, 13.0 * tile).lat < 84.0);
      assert(latOf(0, false, 20.0 * tile, 8.0 * tile).lat > -80.0);
      // Band, x, and y in 100 km, either side of each band's edges.
      let bandChecks = [
        0, 5, 0, 0, 9, 0, 0, 5, 8, 0, 9, 8,
        1, 5, 9, 1, 9, 9, 1, 5, 17, 1, 9, 17,
        2, 5, 18, 2, 9, 18, 2, 5, 26, 2, 9, 26,
        3, 5, 27, 3, 9, 27, 3, 5, 35, 3, 9, 35,
        4, 5, 36, 4, 9, 36, 4, 5, 44, 4, 9, 44,
        5, 5, 45, 5, 9, 45, 5, 5, 53, 5, 9, 53,
        6, 5, 54, 6, 9, 54, 6, 5, 62, 6, 9, 62,
        7, 5, 63, 7, 9, 63, 7, 5, 70, 7, 7, 70, 7, 7, 71, 7, 9, 71,
        8, 5, 71, 8, 6, 71, 8, 6, 72, 8, 9, 72,
        8, 5, 79, 8, 8, 79, 8, 8, 80, 8, 9, 80,
        9, 5, 80, 9, 7, 80, 9, 7, 81, 9, 9, 81,
        9, 5, 95, 9, 9, 95,
      ];
      for (var i = 0; i < bandChecks.length; i += 3) {
        let p = latOf(38, true, bandChecks[i + 1].toFloat64() * tile, bandChecks[i + 2].toFloat64() * tile);
        assert(latitudeBand(p.lat) == bandChecks[i]) { "band ${bandChecks[i].toString()} at ${bandChecks[i + 1].toString()}, ${bandChecks[i + 2].toString()}" }
      }
      // UPS at 86° N.
      let ups = (toUtmUps(new LatLon(86.0, 0.0)) orelse panic()).utmUps;
      assert(ups.zone == 0 && ups.northern && ups.easting == 2000000.0 && (ups.northing - 1555731.570643).abs() < 5.0e-7);
      // Baghdad, both ways.
      let b = toUtmUps(new LatLon(33.3, 44.4)) orelse panic();
      assert(b.utmUps.zone == 38 && b.utmUps.northern);
      assert((b.utmUps.easting - 444140.54491842556).abs() < 1.0e-8 && (b.utmUps.northing - 3684706.3555497774).abs() < 1.0e-8);
      assert((b.convergence - -0.32942222200939597).abs() < 1.0e-13 && (b.scale - 0.99963846934633283).abs() < 1.0e-14);
      let back = latOf(38, true, 444.0e3, 3688.0e3);
      assert((back.lat - 33.329699474122435).abs() < 1.0e-13 && (back.lon - 44.398286386281981).abs() < 1.0e-13);
    }

    test("the equator's hemispheres, and the poles") {
      let n = toUtmUps(new LatLon(0.0, 3.0)) orelse panic();
      let s = toUtmUps(new LatLon(-0.0, 3.0)) orelse panic();
      assert(n.utmUps.northern && n.utmUps.northing == 0.0);
      assert(!s.utmUps.northern && s.utmUps.northing == 10000000.0);
      let p = toUtmUps(new LatLon(90.0, 0.0)) orelse panic();
      assert(p.utmUps.zone == 0 && p.utmUps.easting == 2000000.0 && p.utmUps.northing == 2000000.0);
      let sp = toUtmUps(new LatLon(-90.0, 0.0)) orelse panic();
      assert(!sp.utmUps.northern && sp.utmUps.easting == 2000000.0);
    }
