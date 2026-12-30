# MGRS

The Military Grid Reference System: UTM and UPS coordinates as strings
like `38SMB4414084706`, by GeographicLib's `MGRS` rules (Charles
Karney, MIT; see NOTICE), which follow NGA's standard
(NGA.SIG.0012_2.0.0_UTMUPS). A string is

- for UTM, the zone (1 to 60, one or two digits) and the latitude band,
  a letter from C (80° S) to X (84° N), 8° each (X 12°), skipping I
  and O; for UPS, only a letter for the pole and side: A and B in the
  south, Y and Z in the north, west then east;
- two letters naming the 100 km square, its column and row;
- and `precision` digits of the easting within the square, then as
  many of the northing, truncated: 0 digits for the 100 km square, 5
  for 1 m, up to 11 for 1 µm.

Precision -1 is the grid zone alone (`38S`).

    export class InvalidMgrs(public message: String) extends GeodessaError {
      public toString(): String { message }
    }

A parsed string: the point's UTM or UPS coordinates, and the
precision it had (-1 for a grid zone alone).

    export @data class MgrsResult(public utmUps: UtmUpsPoint, public precision: Int) {}

## Letters

    let codes(s: String): List<Int> {
      let out = new ListBuilder<Int>();
      var i = String.begin;
      while (s.hasIndex(i)) {
        out.add(s[i]);
        i = s.next(i);
      }
      out.toList()
    }

    let latBands = codes("CDEFGHJKLMNPQRSTUVWX");
    let upsBands = codes("ABYZ");
    let utmColumns = [codes("ABCDEFGH"), codes("JKLMNPQR"), codes("STUVWXYZ")];
    let utmRows = codes("ABCDEFGHJKLMNPQRSTUV");
    let upsColumns = [codes("JKLPQRSTUXYZ"), codes("ABCFGHJKLPQR"), codes("RSTUXYZ"), codes("ABCFGHJ")];
    let upsRows = [codes("ABCDEFGHJKLMNPQRSTUVWXYZ"), codes("ABCDEFGHJKLMNP")];

The index of a code point in a set, upper case or lower, or -1.

    let lookup(set: List<Int>, c0: Int): Int {
      let c = if (c0 >= 97 && c0 <= 122) { c0 - 32 } else { c0 };
      for (var k = 0; k < set.length; k += 1) {
        if (set[k] == c) { return k; }
      }
      -1
    }

    let digit(c: Int): Int { if (c >= 48 && c <= 57) { c - 48 } else { -1 } }

    let maxMgrsPrecision = 11;
    // Micrometers per meter: the finest digits.
    let mgrsMult = 1000000.0;
    let utmRowPeriod = 20;
    let utmEvenRowShift = 5;

## Rows and bands

A 100 km square's row, from the row letter's periodic index (0 to
19, from the equator), made true (-90 to 94, negative in the south) by
the latitude band `iband` (-10 for C to 9 for X) and the column `icol`
(0 to 7, from easting 100 km), or `maxUtmSouthRow` (100) if the band
doesn't reach the square. GeographicLib's `UTMRow`: safe bounds for
each band, from its middle, and four special cases where a band's edge
cuts into the next row in some columns, the same for every ellipsoid
in NGA's standard.

    let utmRow(iband: Int, icol: Int, irow0: Int): Int {
      let c = 100.0 * (8.0 * iband.toFloat64() + 4.0) / 90.0;
      let northp = if (iband >= 0) { 1.0 } else { 0.0 };
      let minrow = if (iband > -10) { (c - 4.3 - 0.1 * northp).floor().toInt32Unsafe() } else { -90 };
      let maxrow = if (iband < 9) { (c + 4.4 - 0.1 * northp).floor().toInt32Unsafe() } else { 94 };
      let baserow = (minrow + maxrow) / 2 - utmRowPeriod / 2;
      // The row nearest the band's middle with this letter.
      var irow = (irow0 - baserow + maxUtmSouthRow) % utmRowPeriod + baserow;
      if (!(irow >= minrow && irow <= maxrow)) {
        // Fold the south onto the north, and the east onto the west.
        let sband = if (iband >= 0) { iband } else { -iband - 1 };
        let srow = if (irow >= 0) { irow } else { -irow - 1 };
        let scol = if (icol < 4) { icol } else { -icol + 7 };
        let allowed = (srow == 70 && sband == 8 && scol >= 2) ||
          (srow == 71 && sband == 7 && scol <= 2) ||
          (srow == 79 && sband == 9 && scol >= 1) ||
          (srow == 80 && sband == 8 && scol <= 1);
        if (!allowed) { irow = maxUtmSouthRow; }
      }
      irow
    }

## Formatting

A point's MGRS string, in its standard zone, with `precision` digits
(-1 to 11; 5, for 1 m, by default). Throws an `InvalidUtmUps` as
`toUtmUps` does, or an `InvalidMgrs` for a precision out of range.

    export let toMgrs(point: LatLon, precision: Int = 5): String throws GeodessaError {
      if (precision < -1 || precision > maxMgrsPrecision) {
        throw new InvalidMgrs("precision must be -1 to 11");
      }
      let r = try projectUtmUps(point, standardZone, true);
      try formatMgrs(r.utmUps, point.lat, precision)
    }

UTM or UPS coordinates as an MGRS string. The latitude band comes
from a quick estimate of the latitude, or, where that lies near a
band's edge, from the point itself, as GeographicLib does. Throws an
`InvalidMgrs` for a zone outside 0 to 60, a precision outside -1 to
11, or coordinates outside MGRS's limits: UTM eastings 100 to 900 km
and northings -9,000 to 9,500 km in the north, 1,000 to 19,500 km in
the south (either hemisphere's terms may cross the equator); UPS
1,300 to 2,700 km in the north, 800 to 3,200 km in the south.

    export let utmUpsToMgrs(p: UtmUpsPoint, precision: Int = 5): String throws GeodessaError {
      if (p.zone < 0 || p.zone > 60) { throw new InvalidMgrs("zone must be 0 to 60"); }
      if (precision < -1 || precision > maxMgrsPrecision) {
        throw new InvalidMgrs("precision must be -1 to 11");
      }
      let utm = p.zone != upsZone;
      let problem = limitsError(utm, p.northern, p.easting, p.northing, true);
      if (problem != "") { throw new InvalidMgrs(problem); }
      var lat = 0.0;
      if (utm) {
        let ys = (if (p.northern) { p.northing } else { p.northing - 10000000.0 }) / tile;
        if (ys.abs() < 1.0) {
          lat = 0.9 * ys;
        } else {
          // Bounds on the latitude: from above, a fit for easting 500 km;
          // from below, one for 900 km.
          let latp = 0.901 * ys + (if (ys > 0.0) { 0.135 } else { -0.135 });
          let late = 0.902 * ys * (1.0 - 1.85e-6 * ys * ys);
          lat = latp;
          if (latitudeBand(latp) != latitudeBand(late)) {
            let exact = try unprojectUtmUps(p, true);
            lat = exact.point.lat;
          }
        }
      }
      try formatMgrs(p, lat, precision)
    }

The string, given the latitude for the band. A point on an upper
limit goes in the last square, its digits all nines, as in
GeographicLib (which moves it 4 nm in). One exception, unlike
GeographicLib: a point on the equator given in the south (northing
10,000 km) is written as in the north, band N, since each band holds
its southern edge, so latitudes -0.0 and 0.0 give the same string.
GeographicLib keeps the given hemisphere there, band M with digits all
nines (`31MEV0099` for `31NEA0000`).

    let formatMgrs(p: UtmUpsPoint, lat: Float64, precision: Int): String throws GeodessaError {
      let utm = p.zone != upsZone;
      var northern = p.northern;
      var y = p.northing;
      if (utm && !northern && y == maxUtmSouthRow.toFloat64() * tile) {
        northern = true;
        y = 0.0;
      }
      let m = mgrsMult * tile;
      var ix = (p.easting * mgrsMult).floor();
      var iy = (y * mgrsMult).floor();
      // The upper limits, in squares: UTM's northings in the south run on
      // past the equator, as the north's run below it.
      let maxX = if (utm) { maxUtmCol } else if (northern) { maxUpsNorth } else { maxUpsSouth };
      let maxY = if (!utm) { maxX } else if (northern) { maxUtmNorthRow } else { maxUtmSouthRow + maxUtmNorthRow - minUtmNorthRow };
      if (ix >= maxX.toFloat64() * m) { ix = maxX.toFloat64() * m - 1.0; }
      if (iy >= maxY.toFloat64() * m) { iy = maxY.toFloat64() * m - 1.0; }
      let xh = (ix / m).floor().toInt32Unsafe();
      let yh = (iy / m).floor().toInt32Unsafe();
      let out = new StringBuilder();
      if (utm) {
        // The smallest angle that 90 minus it isn't 90: below it, a
        // latitude counts as the equator, whose band is the hemisphere's.
        let angeps = 1.0 / 70368744177664.0;
        let iband = if (lat.abs() < angeps) { if (northern) { 0 } else { -1 } } else { latitudeBand(lat) };
        let icol = xh - minUtmCol;
        let irow = utmRow(iband, icol, yh % utmRowPeriod);
        if (irow != yh - (if (northern) { minUtmNorthRow } else { maxUtmSouthRow })) {
          throw new InvalidMgrs("latitude ${lat.toString()} is inconsistent with the UTM coordinates");
        }
        if (p.zone < 10) { out.append("0"); }
        out.append(p.zone.toString());
        out.appendCodePoint(latBands[10 + iband]) orelse panic();
        if (precision < 0) { return out.toString(); }
        out.appendCodePoint(utmColumns[(p.zone - 1) % 3][icol]) orelse panic();
        let shift = if ((p.zone - 1) % 2 == 1) { utmEvenRowShift } else { 0 };
        out.appendCodePoint(utmRows[((yh + shift) % utmRowPeriod + utmRowPeriod) % utmRowPeriod]) orelse panic();
      } else {
        let eastp = xh >= upsFalse;
        let iband = (if (northern) { 2 } else { 0 }) + (if (eastp) { 1 } else { 0 });
        out.appendCodePoint(upsBands[iband]) orelse panic();
        if (precision < 0) { return out.toString(); }
        let low = if (northern) { minUpsNorth } else { minUpsSouth };
        let col = xh - (if (eastp) { upsFalse } else { low });
        out.appendCodePoint(upsColumns[iband][col]) orelse panic();
        out.appendCodePoint(upsRows[if (northern) { 1 } else { 0 }][yh - low]) orelse panic();
      }
      if (precision > 0) {
        // The digits within the square, exact: all below 2^53.
        var d = 1.0;
        for (var i = precision; i < maxMgrsPrecision; i += 1) { d *= 10.0; }
        let ex = ((ix - m * xh.toFloat64()) / d).floor();
        let ny = ((iy - m * yh.toFloat64()) / d).floor();
        out.append(padDigits(ex, precision));
        out.append(padDigits(ny, precision));
      }
      out.toString()
    }

    let padDigits(v: Float64, width: Int): String {
      let digits = new ListBuilder<Int>();
      var r = v;
      for (var i = 0; i < width; i += 1) {
        let q = (r / 10.0).floor();
        digits.add((r - 10.0 * q).toInt32Unsafe());
        r = q;
      }
      let out = new StringBuilder();
      for (var i = width - 1; i >= 0; i -= 1) { out.append(digits[i].toString()); }
      out.toString()
    }

## Parsing

An MGRS string's UTM or UPS coordinates: the center of the square it
names if `center` (the default), or its south-west corner. Letters may
be either case. Spaces are ignored (GeographicLib refuses them, but
strings are often written in groups, as `38S MB 44140 84706`). A
grid zone alone gives a point near its middle: on the central meridian
(except 31V, at easting 400 km) at the band's middle latitude, or, for
UPS, at 86° on the 90° E or W meridian. Throws an `InvalidMgrs` saying
what's wrong: a zone outside 1 to 60, a bad band, column, or row
letter, a square the band doesn't reach, an odd number of digits, or
more than 22.

    export let parseMgrs(text: String, center: Boolean = true): MgrsResult throws GeodessaError {
      let all = codes(text);
      let s = new ListBuilder<Int>();
      for (let c of all) {
        if (c != 32) { s.add(c); }
      }
      let len = s.length;
      var p = 0;
      var zone = 0;
      while (p < len && digit(s[p]) >= 0) {
        zone = 10 * zone + digit(s[p]);
        p += 1;
      }
      if (p > 0 && !(zone >= 1 && zone <= 60)) {
        throw new InvalidMgrs("zone ${zone.toString()} not in 1 to 60");
      }
      if (p > 2) { throw new InvalidMgrs("more than 2 digits at the start"); }
      if (len - p < 1) { throw new InvalidMgrs("too short"); }
      let utm = zone != upsZone;
      var iband = lookup(if (utm) { latBands } else { upsBands }, s[p]);
      if (iband < 0) {
        let set = if (utm) { "UTM's C to X" } else { "UPS's A, B, Y, and Z" };
        throw new InvalidMgrs("band letter not in ${set}");
      }
      p += 1;
      let northern = iband >= (if (utm) { 10 } else { 2 });
      if (p == len) {
        // The grid zone alone. A degree of meridian is about 10,000 km
        // over 90.
        let deg = 10000000.0 / (90.0 * tile);
        var x = 0.0;
        var y = 0.0;
        if (utm) {
          x = (if (zone == 31 && iband == 17) { 4.0 } else { 5.0 }) * tile;
          y = (8.0 * (iband.toFloat64() - 9.5) * deg + 0.5).floor() * tile + (if (northern) { 0.0 } else { 10000000.0 });
        } else {
          let side = if ((iband & 1) == 1) { 1.0 } else { -1.0 };
          x = (side * (4.0 * deg + 0.5).floor() + upsFalse.toFloat64()) * tile;
          y = upsFalse.toFloat64() * tile;
        }
        return new MgrsResult(new UtmUpsPoint(zone, northern, x, y), -1);
      }
      if (len - p < 2) { throw new InvalidMgrs("missing the row letter"); }
      let colSet = if (utm) { utmColumns[(zone - 1) % 3] } else { upsColumns[iband] };
      let rowSet = if (utm) { utmRows } else { upsRows[if (northern) { 1 } else { 0 }] };
      var icol = lookup(colSet, s[p]);
      if (icol < 0) { throw new InvalidMgrs("column letter not in the zone's set"); }
      var irow = lookup(rowSet, s[p + 1]);
      if (irow < 0) { throw new InvalidMgrs("row letter not in the zone's set"); }
      p += 2;
      if (utm) {
        if ((zone - 1) % 2 == 1) { irow = (irow + utmRowPeriod - utmEvenRowShift) % utmRowPeriod; }
        iband -= 10;
        irow = utmRow(iband, icol, irow);
        if (irow == maxUtmSouthRow) { throw new InvalidMgrs("square not in the zone's band"); }
        irow = if (northern) { irow } else { irow + 100 };
        icol += minUtmCol;
      } else {
        let eastp = (iband & 1) == 1;
        let low = if (northern) { minUpsNorth } else { minUpsSouth };
        icol += if (eastp) { upsFalse } else { low };
        irow += low;
      }
      let ndigits = len - p;
      for (var i = p; i < len; i += 1) {
        if (digit(s[i]) < 0) { throw new InvalidMgrs("not a digit after the square letters"); }
      }
      if (ndigits % 2 == 1) { throw new InvalidMgrs("an odd number of digits"); }
      let precision = ndigits / 2;
      if (precision > maxMgrsPrecision) { throw new InvalidMgrs("more than 22 digits"); }
      var unit = 1.0;
      var x1 = icol.toFloat64();
      var y1 = irow.toFloat64();
      for (var i = 0; i < precision; i += 1) {
        unit *= 10.0;
        x1 = 10.0 * x1 + digit(s[p + i]).toFloat64();
        y1 = 10.0 * y1 + digit(s[p + i + precision]).toFloat64();
      }
      if (center) {
        unit *= 2.0;
        x1 = 2.0 * x1 + 1.0;
        y1 = 2.0 * y1 + 1.0;
      }
      new MgrsResult(new UtmUpsPoint(zone, northern, tile * x1 / unit, tile * y1 / unit), precision)
    }

## Tests

Against [reference strings](utm-cases.temper.md) from NGA's
definitions, at every precision; then each parsed back, which must
give the corner of the square holding the point.

    test("MGRS strings against reference cases") {
      for (var k = 0; k < mgrsPoints.length; k += 1) {
        let c = mgrsPoints[k];
        let expected = mgrsTexts[k];
        let point = new LatLon(c[0], c[1]);
        // floor() first: Temper's Java output casts a list's element
        // straight to int, which javac refuses.
        let precision = c[2].floor().toInt32Unsafe();
        let text = toMgrs(point, precision) orelse panic();
        assert(text == expected) { "${c[0].toString()} ${c[1].toString()} ${precision.toString()}: ${text}, not ${expected}" }
        let parsed = parseMgrs(expected, false) orelse panic();
        assert(parsed.precision == precision);
        if (precision < 0) { continue; }
        let u = (toUtmUps(point) orelse panic()).utmUps;
        var unit = 100000.0;
        for (var i = 0; i < precision; i += 1) { unit /= 10.0; }
        let corner = parsed.utmUps;
        assert(corner.zone == u.zone && u.easting - corner.easting >= 0.0 && u.easting - corner.easting < unit) { expected }
        // On the equator a southern point is written as northern.
        let dy = if (corner.northern == u.northern) { u.northing - corner.northing } else { u.northing - 10000000.0 - corner.northing };
        assert(dy >= 0.0 && dy < unit) { expected }
      }
    }

Every band holds exactly the 100 km squares it reaches, as found from
the projection: rows within its reach parse, and rows two or more
beyond don't (GeographicLib's bounds leave a row's slack beyond).

    test("MGRS: which squares each band holds") {
      for (let b of bandRows) {
        let iband = b[0] - 10;
        let icol = b[1];
        for (var row = b[2] - 4; row <= b[3] + 4; row += 1) {
          let periodic = ((row % utmRowPeriod) + utmRowPeriod) % utmRowPeriod;
          let got = utmRow(iband, icol, periodic);
          if (row >= b[2] && row <= b[3]) {
            assert(got == row) { "band ${b[0].toString()} col ${icol.toString()} row ${row.toString()}: ${got.toString()}" }
          } else if (row < b[2] - 1 || row > b[3] + 1) {
            assert(got != row) { "band ${b[0].toString()} col ${icol.toString()} row ${row.toString()} accepted" }
          }
        }
      }
    }

    let mgrsError(text: String): String {
      do { parseMgrs(text); "ok" } catch (e) { e.message }
    }

    let toMgrsError(lat: Float64, lon: Float64, precision: Int): String {
      do { toMgrs(new LatLon(lat, lon), precision); "ok" } catch (e) { e.message }
    }

    let mgrsAt(text: String): UtmUpsPoint { (parseMgrs(text) orelse panic()).utmUps }

    test("MGRS parsing: centers, case, spaces, grid zones, UPS") {
      let a = mgrsAt("38SMB4488");
      assert(a.zone == 38 && a.northern && a.easting == 444500.0 && a.northing == 3688500.0);
      let b = mgrsAt("38smb 44 88");
      assert(b.easting == 444500.0 && b.northing == 3688500.0);
      let corner = (parseMgrs("38SMB4488", false) orelse panic()).utmUps;
      assert(corner.easting == 444000.0 && corner.northing == 3688000.0);
      // A one-digit zone, and the south.
      let c = mgrsAt("4QFJ1234567890");
      assert(c.zone == 4 && c.northern && c.easting == 612345.5 && c.northing == 2367890.5);
      let s = mgrsAt("33HWD0000000000");
      assert(!s.northern && s.easting == 500000.5);
      // Grid zones alone.
      let gz = parseMgrs("38S") orelse panic();
      assert(gz.precision == -1 && gz.utmUps.easting == 500000.0 && gz.utmUps.northing == 4000000.0);
      assert(mgrsAt("31V").easting == 400000.0);
      assert(mgrsAt("Z").zone == 0 && mgrsAt("Z").easting == 2400000.0 && mgrsAt("A").easting == 1600000.0);
      // UPS: the north pole's square, both ways.
      let pole = mgrsAt("ZAH0000000000");
      assert(pole.zone == 0 && pole.northern && pole.easting == 2000000.5 && pole.northing == 2000000.5);
      assert((toMgrs(new LatLon(90.0, 0.0)) orelse panic()) == "ZAH0000000000");
      assert((toMgrs(new LatLon(-90.0, 0.0)) orelse panic()) == "BAN0000000000");
      // The finest precision.
      let fine = mgrsAt("38SMB4414054491884706355550");
      assert((fine.easting - 444140.5449185).abs() < 1.0e-9 && (fine.northing - 3684706.3555505).abs() < 1.0e-9);
    }

GeographicLib's own cases: its `GeoConvert` regression tests
(`tests/CMakeLists.txt`: rounding at 1 m and finer, the digits'
consistency at the equator, UPS at each precision), the examples in
`GeoConvert`'s documentation, and the squares its `MGRS::Reverse`
documentation says a band may or may not name: a neighboring band's
letter is allowed if the band reaches into the square.

    let fromMgrs(text: String): LatLon {
      (fromUtmUps((parseMgrs(text) orelse panic()).utmUps) orelse panic()).point
    }

    test("MGRS: GeographicLib's cases") {
      assert((toMgrs(new LatLon(33.3, 44.4), 2) orelse panic()) == "38SMB4484");
      let smb = fromMgrs("38smb");
      assert(formatLatitude(smb.lat, dmsSeconds, 1, asciiMarks) == "32d59'14.1\"N");
      assert(formatLongitude(smb.lon, dmsSeconds, 1, asciiMarks) == "044d27'53.4\"E");
      assert((utmUpsToMgrs(new UtmUpsPoint(38, true, 444140.6, 3684706.3), 8) orelse panic()) == "38SMB4414060084706300");
      assert((utmUpsToMgrs(new UtmUpsPoint(38, true, 500000.0, 63.811), 8) orelse panic()) == "38NNF0000000000063811");
      assert((utmUpsToMgrs(new UtmUpsPoint(38, true, 500000.0, 63.811), 9) orelse panic()) == "38NNF000000000000638110");
      let ups = new UtmUpsPoint(0, false, 2746000.0, 1515000.0);
      assert((utmUpsToMgrs(ups, -1) orelse panic()) == "B");
      assert((utmUpsToMgrs(ups, 0) orelse panic()) == "BKH");
      assert((utmUpsToMgrs(ups, 1) orelse panic()) == "BKH41");
      // GeoConvert's examples.
      let p = fromMgrs("38SMB4488");
      assert((p.lat - 33.33424).abs() < 5.0e-6 && (p.lon - 44.40363).abs() < 5.0e-6);
      assert(formatLatitude(p.lat, dmsSeconds, 2, colons) == "33:20:03.25N");
      assert(formatLongitude(p.lon, dmsSeconds, 2, colons) == "044:24:13.06E");
      let u = mgrsAt("38SMB4488");
      assert(u.zone == 38 && u.northern && u.easting == 444500.0 && u.northing == 3688500.0);
      let e = parseLatLon("E44d24 N33d20") orelse panic();
      assert((toMgrs(e, 2) orelse panic()) == "38SMB4488");
      // Neighboring bands: 64° N crosses 38[VW]LS, the equator 38MPE and
      // 38NPF, and the prime meridian ZAB and YZB; not the others.
      assert(mgrsError("38VLS") == "ok" && mgrsError("38WLS") == "ok");
      assert(mgrsError("38VMS") == "square not in the zone's band");
      assert(mgrsError("38MPE") == "ok" && mgrsError("38NPF") == "ok");
      assert(mgrsError("38NPE") == "square not in the zone's band");
      assert(mgrsError("38MPF") == "square not in the zone's band");
      assert(mgrsError("ZAB") == "ok" && mgrsError("YZB") == "ok");
      assert(mgrsError("YAB") == "column letter not in the zone's set");
      assert(mgrsError("ZZB") == "column letter not in the zone's set");
    }

    test("MGRS parsing errors") {
      assert(mgrsError("") == "too short");
      assert(mgrsError("38") == "too short");
      assert(mgrsError("138SMB") == "zone 138 not in 1 to 60");
      assert(mgrsError("038SMB") == "more than 2 digits at the start");
      assert(mgrsError("61SMB") == "zone 61 not in 1 to 60");
      assert(mgrsError("0SMB") == "zone 0 not in 1 to 60");
      assert(mgrsError("38IMB") == "band letter not in UTM's C to X");
      assert(mgrsError("38YMB") == "band letter not in UTM's C to X");
      assert(mgrsError("CAA") == "band letter not in UPS's A, B, Y, and Z");
      assert(mgrsError("38SM") == "missing the row letter");
      assert(mgrsError("38SAB") == "column letter not in the zone's set");
      assert(mgrsError("38SMW") == "row letter not in the zone's set");
      assert(mgrsError("38SMV") == "square not in the zone's band");
      assert(mgrsError("38SMB123") == "an odd number of digits");
      assert(mgrsError("38SMB12a4") == "not a digit after the square letters");
      assert(mgrsError("38SMB123456789012345678901234") == "more than 22 digits");
      assert(mgrsError("ZDH") == "column letter not in the zone's set");
      assert(mgrsError("ZAQ") == "row letter not in the zone's set");
      assert(mgrsError("38SMB12345678901234567890") == "ok");
    }

    test("MGRS formatting: limits, precision, the equator") {
      assert(toMgrsError(0.0, 0.0, 12) == "precision must be -1 to 11");
      assert(toMgrsError(0.0, 0.0, -2) == "precision must be -1 to 11");
      assert(toMgrsError(91.0, 0.0, 5) == "latitude must be in [-90, 90] and longitude finite");
      // The equator: north, and south written as north (GeographicLib
      // writes the second as 31MEV0099).
      assert((toMgrs(new LatLon(0.0, 3.0), 2) orelse panic()) == "31NEA0000");
      assert((toMgrs(new LatLon(-0.0, 3.0), 2) orelse panic()) == "31NEA0000");
      assert((toMgrs(new LatLon(-1.0e-9, 3.0), 2) orelse panic()) == "31MEV0099");
      // From UTM coordinates, with the band estimated or found.
      let u = toUtmUps(new LatLon(33.3, 44.4)) orelse panic();
      assert((utmUpsToMgrs(u.utmUps, 3) orelse panic()) == "38SMB441847");
      assert((utmUpsToMgrs(new UtmUpsPoint(31, true, 900000.0, 100.0), 1) orelse panic()) == "31NHA90");
      let near64 = toUtmUps(new LatLon(64.0001, 5.0)) orelse panic();
      assert((utmUpsToMgrs(near64.utmUps, -1) orelse panic()) == "31W");
      let tooFar = do { utmUpsToMgrs(new UtmUpsPoint(31, true, 950000.0, 100.0)); "ok" } catch (e) { e.message };
      assert(tooFar == "easting out of range for MGRS UTM north");
      let ups = do { utmUpsToMgrs(new UtmUpsPoint(0, true, 1250000.0, 2000000.0)); "ok" } catch (e) { e.message };
      assert(ups == "easting out of range for MGRS UPS north");
      // Either hemisphere's terms across the equator.
      let n1 = utmUpsToMgrs(new UtmUpsPoint(31, false, 500000.0, 10050000.0)) orelse panic();
      let n2 = utmUpsToMgrs(new UtmUpsPoint(31, true, 500000.0, 50000.0)) orelse panic();
      assert(n1 == "31NEA0000050000" && n2 == n1) { n1 }
      let s1 = utmUpsToMgrs(new UtmUpsPoint(31, true, 500000.0, -50000.0)) orelse panic();
      let s2 = utmUpsToMgrs(new UtmUpsPoint(31, false, 500000.0, 9950000.0)) orelse panic();
      assert(s1 == "31MEV0000050000" && s2 == s1) { s1 }
      // Past 84° N in UTM coordinates, band X still holds the square.
      assert((utmUpsToMgrs(new UtmUpsPoint(31, true, 500000.0, 9400000.0), 0) orelse panic()) == "31XEQ");
    }
