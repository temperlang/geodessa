# Coordinate strings

Angles as text, in decimal degrees, degrees and decimal minutes, or
degrees, minutes, and seconds, with hemisphere letters or signs:
`40°26′46″N`, `W 79°58.933'`, `40:26:46`, `-40.446195`. Formatting and
parsing follow GeographicLib's `DMS` class (Charles Karney, MIT; see
NOTICE), which sets the rules here unless noted.

## Formatting

Formatting rounds correctly, as C's `printf` does (ties to even, on the
exact binary value), and carries: 59.99996″ to one decimal is `00.0″`
of the next minute, never `60.0″`. Precision is capped where a double
runs out of digits: 15 decimals of degrees, 13 of minutes, 11 of
seconds. Latitudes get N or S and two-digit degrees, longitudes E or W
and three, azimuths three digits in [0, 360) (so 359.9999° to no
decimals is `360°`, as GeographicLib gives); other angles a leading
`-` when negative. Negative zero counts as negative, as GeographicLib
counts it. Unlike GeographicLib, longitudes are reduced to [-180, 180]
first. Decimal degrees get a degree mark in the marked styles, as in
GeographicLib's JavaScript. Every digit is exact, of any double: from
10²¹ up, GeographicLib's JavaScript writes an exponent instead.

Marks after degrees, minutes, and seconds, or a separator between
them, built by name, as in `{ class: DmsStyle, degree: "°", minute:
"′", second: "″" }`.

    export @data class DmsStyle(
      public degree: String = "",
      public minute: String = "",
      public second: String = "",
      public separator: String = "",
    ) {}

`40°26′46″N`, `40d26'46"N` (GeographicLib's own), and `40:26:46N`.

    export let unicodeMarks = { class: DmsStyle, degree: "°", minute: "′", second: "″" };
    export let asciiMarks = { class: DmsStyle, degree: "d", minute: "'", second: "\"" };
    export let colons = { class: DmsStyle, separator: ":" };

The last component written: whole degrees with a fraction, minutes, or
seconds. A type of its own, so it can't trade places with the
precision.

    export class DmsUnit(public index: Int) {}

    export let dmsDegrees = new DmsUnit(0);
    export let dmsMinutes = new DmsUnit(1);
    export let dmsSeconds = new DmsUnit(2);

    export let formatAngle(angle: Float64, trailing: DmsUnit, precision: Int, style: DmsStyle = unicodeMarks): String {
      encode(angle, trailing.index, precision, 0, style)
    }
    export let formatLatitude(lat: Float64, trailing: DmsUnit, precision: Int, style: DmsStyle = unicodeMarks): String {
      encode(lat, trailing.index, precision, 1, style)
    }
    export let formatLongitude(lon: Float64, trailing: DmsUnit, precision: Int, style: DmsStyle = unicodeMarks): String {
      encode(lon, trailing.index, precision, 2, style)
    }
    export let formatAzimuth(azi: Float64, trailing: DmsUnit, precision: Int, style: DmsStyle = unicodeMarks): String {
      encode(azi, trailing.index, precision, 3, style)
    }

`kind` is 0 for a plain angle, 1 latitude, 2 longitude, 3 azimuth.

    let encode(angle0: Float64, trailing0: Int, precision0: Int, kind: Int, style: DmsStyle): String {
      if (isNan(angle0)) { return "nan"; }
      if (!isFinite(angle0)) { return if (angle0 < 0.0) { "-inf" } else { "inf" }; }
      let trailing = trailing0.max(0).min(2);
      let prec = precision0.max(0).min(15 - 2 * trailing);
      var angle = angle0;
      if (kind == 2) { angle = angNormalize(angle); }
      if (kind == 3) {
        angle = angNormalize(angle);
        angle = if (lt0(angle)) { angle + 360.0 } else { 0.0 + angle };
      }
      let negative = signBit(angle);
      let width = if (kind == 0) { 1 } else { 1 + kind.min(2) };
      let out = new StringBuilder();
      if (kind == 0 && negative) { out.append("-"); }
      writeDms(out, angle.abs(), trailing, prec, width, style);
      if (kind == 1) { out.append(if (negative) { "S" } else { "N" }); }
      if (kind == 2) { out.append(if (negative) { "W" } else { "E" }); }
      out.toString()
    }

The digits and marks of a nonnegative angle, its whole degrees
zero-filled to `width`.

    let writeDms(out: StringBuilder, a: Float64, trailing: Int, prec: Int, width: Int, style: DmsStyle): Void {
      let scale = if (trailing == 2) { 3600.0 } else if (trailing == 1) { 60.0 } else { 1.0 };
      let idegree = if (trailing == 0) { 0.0 } else { a.floor() };
      let r = roundFixed((a - idegree) * scale, prec);
      let frac = if (prec > 0) { ".${r.fraction}" } else { "" };
      let marks = style.separator == "";
      if (trailing == 0) {
        out.append(padded(r.whole, width));
        out.append(frac);
        if (marks) { out.append(style.degree); }
      } else {
        var i = r.whole;
        var tail = "";
        if (trailing == 2) {
          tail = "${padded(i % 60.0, 2)}${frac}";
          i = (i / 60.0).floor();
        }
        let minutes = if (trailing == 2) { padded(i % 60.0, 2) } else { "${padded(i % 60.0, 2)}${frac}" };
        i = (i / 60.0).floor();
        out.append(padded(i + idegree, width));
        out.append(if (marks) { style.degree } else { style.separator });
        out.append(minutes);
        if (trailing == 2) {
          out.append(if (marks) { style.minute } else { style.separator });
          out.append(tail);
          if (marks) { out.append(style.second); }
        } else if (marks) {
          out.append(style.minute);
        }
      }
    }

A nonnegative `x` rounded to `prec` decimals: the whole part, and the
decimals as digits. Exact: the whole part comes off first, exactly, so
the fraction times `10^prec` stays below 2^53, and that product is
split into its rounded value and its error (Dekker's two-product), so
halfway cases are told apart from near misses, and ties go to even.

    class Fixed(public whole: Float64, public fraction: String) {}

    let roundFixed(x: Float64, prec: Int): Fixed {
      var p10 = 1.0;
      for (var k = 0; k < prec; k += 1) { p10 *= 10.0; }
      let w = x.floor();
      let p = (x - w) * p10;
      let e = productError(x - w, p10, p);
      var n = p.floor();
      let f = p - n;
      var up = false;
      if (f > 0.75) {
        up = true;
      } else if (f >= 0.25) {
        let t = (f - 0.5) + e;
        let last = if (prec > 0) { n } else { w };
        up = t > 0.0 || (isZero(t) && last % 2.0 == 1.0);
      }
      if (up) { n += 1.0; }
      // A carry into the whole part.
      if (n == p10) { return new Fixed(w + 1.0, if (prec > 0) { padded(0.0, prec) } else { "" }); }
      new Fixed(w, if (prec > 0) { padded(n, prec) } else { "" })
    }

`a * b - p` exactly, for `p = a * b` rounded, by Dekker's splitting.

    let productError(a: Float64, b: Float64, p: Float64): Float64 {
      let ca = 134217729.0 * a;
      let ah = ca - (ca - a);
      let al = a - ah;
      let cb = 134217729.0 * b;
      let bh = cb - (cb - b);
      let bl = b - bh;
      ((ah * bh - p) + ah * bl + al * bh) + al * bl
    }

    let digitText = ["0", "1", "2", "3", "4", "5", "6", "7", "8", "9"];

A whole number, in decimal, zero-filled to `width` digits. Every
digit is exact: from 2^53 up, where a double is `m * 2^k` for a whole
`m` below 2^53, `m` is doubled `k` times in base-10⁷ limbs.

    let padded(n: Float64, width: Int): String {
      let digits = new ListBuilder<String>();
      var m = n;
      if (m >= 9007199254740992.0) {
        var k = 0;
        while (m >= 9007199254740992.0) {
          m /= 2.0;
          k += 1;
        }
        let limbs = new ListBuilder<Float64>();
        while (m >= 1.0) {
          let r = m % 1.0e7;
          limbs.add(r);
          m = (m - r) / 1.0e7;
        }
        for (var j = 0; j < k; j += 1) {
          var carry = 0.0;
          for (var i = 0; i < limbs.length; i += 1) {
            let v = limbs[i] * 2.0 + carry;
            carry = if (v >= 1.0e7) { 1.0 } else { 0.0 };
            limbs.set(i, v - carry * 1.0e7);
          }
          if (carry > 0.0) { limbs.add(carry); }
        }
        for (var i = 0; i < limbs.length; i += 1) {
          var limb = limbs[i];
          for (var d = 0; d < 7; d += 1) {
            let q = (limb / 10.0).floor();
            digits.add(digitText[(limb - q * 10.0).toInt32Unsafe()]);
            limb = q;
          }
        }
        while (digits.length > 1 && digits[digits.length - 1] == "0") { digits.removeLast(); }
      }
      while (m >= 1.0) {
        let q = (m / 10.0).floor();
        digits.add(digitText[(m - q * 10.0).toInt32Unsafe()]);
        m = q;
      }
      while (digits.length < width) { digits.add("0"); }
      let out = new StringBuilder();
      for (var k = digits.length - 1; k >= 0; k -= 1) { out.append(digits[k]); }
      out.toString()
    }

## Parsing

    export class InvalidCoordinate(public message: String, public position: Int) extends GeodessaError {}

An angle in degrees, and its hemisphere letter, upper case: `N`, `S`,
`E`, `W`, or empty when there was none.

    export @data class DmsAngle(public degrees: Float64, public hemisphere: String) {}

One angle. Its components are a number with a mark (`d`, `°`, `º`,
`⁰`, `˚`, `∘`, or `*` for degrees; `'`, `′`, `´`, `‘`, `’`, or `‵`
for minutes; `"`, `″`, `“`, `”`, `‶`, `˝`, or `''` for seconds), or
without one, the unit after the last (degrees first). Colons or spaces
may separate unmarked components instead. Minutes and seconds must be
below 60, and only the last component may have a fraction. A sign
(`+`, `-`, or a Unicode minus or dash) may lead, or a hemisphere letter
(any case) lead or trail; S and W are negative. Spaces around
components are ignored. `nan`, `inf`, and `infinity`, in any case
and with an optional sign but no hemisphere, read as themselves, so
formatted NaN and infinities come back.

Stricter than GeographicLib: a sign and a hemisphere together are an
error (GeographicLib multiplies them), marks must come in order, and
there are no exponents or sums of angles. Nor are there minutes or
seconds of `60.0` (GeographicLib takes 60 with a fraction, though not
without), GeographicLib's other spellings of NaN and infinity (`inf0`,
MSVC's `1.#INF`), or its rarer lookalikes
(`` ` ``, `ʹ`, `ˊ`, `ˋ`, `‛`, `ʺ`, `‟`, `′′`, `—`, `➕`, `➖`, and the
figure, hair, and zero-width spaces). Spaces between components are
more lenient: GeographicLib refuses them. Errors are an
`InvalidCoordinate` with the position of the problem, counting code
points from 0.

    export let parseAngle(text: String): DmsAngle throws GeodessaError {
      let cps = codePoints(text);
      try decodeAngle(cps, 0, cps.length)
    }

    let codePoints(s: String): List<Int> {
      let b = new ListBuilder<Int>();
      var i = String.begin;
      while (s.hasIndex(i)) {
        b.add(s[i]);
        i = s.next(i);
      }
      b.toList()
    }

    let isSpace(c: Int): Boolean {
      c == 32 || c == 9 || c == 10 || c == 13 || c == 0xa0 || c == 0x2009 || c == 0x202f
    }

    let isDigit(c: Int): Boolean { c >= 48 && c <= 57 }

    let isMinus(c: Int): Boolean {
      c == 45 || c == 0x2212 || c == 0x2010 || c == 0x2011 || c == 0x2012 || c == 0x2013
    }

The hemisphere a letter names, as its upper-case letter, or "".

    let hemisphereOf(c: Int): String {
      if (c == 78 || c == 110) { "N" } else if (c == 83 || c == 115) { "S" } else if (c == 69 || c == 101) {
        "E"
      } else if (c == 87 || c == 119) { "W" } else { "" }
    }

The unit a mark at `i` names (0, 1, or 2) and its length in code
points, packed as `unit + 3 * length`, or -1.

    let markAt(cps: List<Int>, i: Int, end: Int): Int {
      let c = cps[i];
      if (c == 100 || c == 68 || c == 0xb0 || c == 0xba || c == 0x2070 || c == 0x2da || c == 0x2218 || c == 42) {
        return 3;
      }
      if (c == 39 && i + 1 < end && cps[i + 1] == 39) { return 2 + 6; }
      if (c == 39 || c == 0x2032 || c == 0xb4 || c == 0x2018 || c == 0x2019 || c == 0x2035) { return 1 + 3; }
      if (c == 34 || c == 0x2033 || c == 0x201c || c == 0x201d || c == 0x2036 || c == 0x2dd) { return 2 + 3; }
      -1
    }

    let fail(message: String, position: Int): Void throws GeodessaError {
      throw new InvalidCoordinate("${message} at ${position.toString()}", position);
    }

`nan`, `inf`, or `infinity`, in any case, with an optional sign, and
only spaces after: its value, or null.

    let numberWord(cps: List<Int>, begin: Int, end: Int): Float64? {
      var i = begin;
      var sign = 1.0;
      if (cps[i] == 43 || isMinus(cps[i])) {
        if (isMinus(cps[i])) { sign = -1.0; }
        i += 1;
        while (i < end && isSpace(cps[i])) { i += 1; }
      }
      var e = end;
      while (e > i && isSpace(cps[e - 1])) { e -= 1; }
      if (isWord(cps, i, e, "nan")) { return NaN; }
      if (isWord(cps, i, e, "inf") || isWord(cps, i, e, "infinity")) { return sign * Infinity; }
      null
    }

Whether code points `begin` to `end` spell `word`, ignoring ASCII
case.

    let isWord(cps: List<Int>, begin: Int, end: Int, word: String): Boolean {
      var k = begin;
      var j = String.begin;
      while (word.hasIndex(j)) {
        if (k >= end) { return false; }
        let c = cps[k];
        let lower = if (c >= 65 && c <= 90) { c + 32 } else { c };
        if (lower != word[j]) { return false; }
        k += 1;
        j = word.next(j);
      }
      k == end
    }

    let decodeAngle(cps: List<Int>, begin: Int, end: Int): DmsAngle throws GeodessaError {
      var i = begin;
      while (i < end && isSpace(cps[i])) { i += 1; }
      if (i == end) { throw new InvalidCoordinate("empty coordinate", i); }
      let word = numberWord(cps, i, end);
      if (word != null) { return new DmsAngle(word, ""); }
      var hemisphere = "";
      var sign = 1.0;
      var signed = false;
      if (hemisphereOf(cps[i]) != "") {
        hemisphere = hemisphereOf(cps[i]);
        i += 1;
        while (i < end && isSpace(cps[i])) { i += 1; }
      }
      if (i < end && (cps[i] == 43 || isMinus(cps[i]))) {
        if (hemisphere != "") { try fail("a sign and a hemisphere together", i); }
        if (isMinus(cps[i])) { sign = -1.0; }
        signed = true;
        i += 1;
      }
      let values = new ListBuilder<Float64>();
      let starts = new ListBuilder<Int>();
      for (var k = 0; k < 3; k += 1) {
        values.add(0.0);
        starts.add(0);
      }
      var lastUnit = -1;
      var count = 0;
      // 0 unknown, 1 marks, 2 colons.
      var mode = 0;
      var fractionAt = -1;
      // Just past a colon that no number has followed yet, or -1.
      var colonAt = -1;
      while (true) {
        while (i < end && isSpace(cps[i])) { i += 1; }
        if (i == end || hemisphereOf(cps[i]) != "") { break; }
        let numStart = i;
        if (!(isDigit(cps[i]) || cps[i] == 46)) {
          try fail("unexpected character", i);
        }
        let digits = new StringBuilder();
        var any = false;
        // Leading zeros dropped, which toFloat64 refuses.
        var lead = true;
        while (i < end && isDigit(cps[i])) {
          if (!(lead && cps[i] == 48)) {
            digits.append(digitText[cps[i] - 48]);
            lead = false;
          }
          any = true;
          i += 1;
        }
        if (lead) { digits.append("0"); }
        var fraction = false;
        if (i < end && cps[i] == 46) {
          fraction = true;
          digits.append(".");
          i += 1;
          var fany = false;
          while (i < end && isDigit(cps[i])) {
            digits.append(digitText[cps[i] - 48]);
            fany = true;
            any = true;
            i += 1;
          }
          if (!fany) { digits.append("0"); }
        }
        if (!any) { try fail("missing number", numStart); }
        if (fractionAt >= 0) { try fail("only the last component may have a fraction", fractionAt); }
        if (fraction) { fractionAt = numStart; }
        while (i < end && isSpace(cps[i])) { i += 1; }
        var unit = lastUnit + 1;
        if (i < end && markAt(cps, i, end) >= 0) {
          if (mode == 2) { try fail("unexpected character", i); }
          mode = 1;
          let m = markAt(cps, i, end);
          unit = m % 3;
          if (unit <= lastUnit) { try fail("repeated or misordered component", i); }
          i += m / 3;
        } else if (unit > 2) {
          try fail("too many components", numStart);
        }
        values.set(unit, digits.toString().toFloat64() orelse panic());
        starts.set(unit, numStart);
        lastUnit = unit;
        count += 1;
        while (i < end && isSpace(cps[i])) { i += 1; }
        if (i < end && cps[i] == 58) {
          if (mode == 1) { try fail("unexpected character", i); }
          mode = 2;
          i += 1;
          colonAt = i;
        } else {
          colonAt = -1;
        }
      }
      if (colonAt >= 0) { try fail("missing number", colonAt); }
      if (count == 0) { try fail("missing number", i); }
      if (i < end && hemisphereOf(cps[i]) != "") {
        if (hemisphere != "") { try fail("more than one hemisphere", i); }
        if (signed) { try fail("a sign and a hemisphere together", i); }
        hemisphere = hemisphereOf(cps[i]);
        i += 1;
        while (i < end && isSpace(cps[i])) { i += 1; }
      }
      if (i < end) { try fail("unexpected character", i); }
      if (!(values[1] < 60.0)) { try fail("minutes must be less than 60", starts[1]); }
      if (!(values[2] < 60.0)) { try fail("seconds must be less than 60", starts[2]); }
      if (hemisphere == "S" || hemisphere == "W") { sign = -1.0; }
      new DmsAngle(sign * (values[0] + (values[1] + values[2] / 60.0) / 60.0), hemisphere)
    }

## Pairs

A latitude and longitude. Hemisphere letters, when given, say which is
which, in either order; one letter is enough. Without them, the
function's name gives the order: `parseLatLon` takes latitude first,
`parseLonLat` longitude first, and neither guesses. The two are split
at a comma, or else after a component ending in a hemisphere letter or
before one starting with one, or else at the only run of spaces.
Latitudes must be in [-90, 90] and longitudes in [-540, 540), reduced
to [-180, 180], or NaN, as GeographicLib's C++ `DecodeLatLon` says.

    export let parseLatLon(text: String): LatLon throws GeodessaError { try decodePair(text, false) }

    export let parseLonLat(text: String): LatLon throws GeodessaError { try decodePair(text, true) }

    let decodePair(text: String, lonFirst: Boolean): LatLon throws GeodessaError {
      let cps = codePoints(text);
      let n = cps.length;
      let split = splitPoint(cps);
      if (split < 0) { throw new InvalidCoordinate("expected two coordinates", 0); }
      let comma = cps[split] == 44;
      let a = try decodeAngle(cps, 0, split);
      let b = try decodeAngle(cps, if (comma) { split + 1 } else { split }, n);
      let aLat = a.hemisphere == "N" || a.hemisphere == "S";
      let aLon = a.hemisphere == "E" || a.hemisphere == "W";
      let bLat = b.hemisphere == "N" || b.hemisphere == "S";
      let bLon = b.hemisphere == "E" || b.hemisphere == "W";
      if (aLat && bLat) { throw new InvalidCoordinate("both are latitudes", 0); }
      if (aLon && bLon) { throw new InvalidCoordinate("both are longitudes", 0); }
      let swap = if (aLat || bLon) { false } else if (aLon || bLat) { true } else { lonFirst };
      let lat = if (swap) { b.degrees } else { a.degrees };
      let lon = if (swap) { a.degrees } else { b.degrees };
      if (!(isNan(lat) || lat >= -90.0 && lat <= 90.0)) { throw new InvalidCoordinate("latitude must be in [-90, 90]", 0); }
      if (!(isNan(lon) || lon >= -540.0 && lon < 540.0)) { throw new InvalidCoordinate("longitude must be in [-540, 540)", 0); }
      new LatLon(lat, angNormalize(lon))
    }

Where the second coordinate starts: the comma, or the start of the
second part, or -1 if it can't tell.

    let splitPoint(cps: List<Int>): Int {
      let n = cps.length;
      var comma = -1;
      for (var i = 0; i < n; i += 1) {
        if (cps[i] == 44) {
          if (comma >= 0) { return -1; }
          comma = i;
        }
      }
      if (comma >= 0) { return comma; }
      // Space-separated tokens, as start and end indexes.
      let starts = new ListBuilder<Int>();
      let ends = new ListBuilder<Int>();
      var i = 0;
      while (i < n) {
        while (i < n && isSpace(cps[i])) { i += 1; }
        if (i == n) { break; }
        starts.add(i);
        while (i < n && !isSpace(cps[i])) { i += 1; }
        ends.add(i);
      }
      let count = starts.length;
      var digits = false;
      var lettered = false;
      for (var k = 0; k < count; k += 1) {
        if (hemisphereOf(cps[starts[k]]) != "" || hemisphereOf(cps[ends[k] - 1]) != "") { lettered = true; }
      }
      if (!lettered) { return if (count == 2) { starts[1] } else { -1 }; }
      for (var k = 0; k < count - 1; k += 1) {
        for (var j = starts[k]; j < ends[k]; j += 1) {
          if (isDigit(cps[j])) { digits = true; }
        }
        if (digits && (hemisphereOf(cps[ends[k] - 1]) != "" || hemisphereOf(cps[starts[k + 1]]) != "")) {
          return starts[k + 1];
        }
      }
      if (count == 2) { starts[1] } else { -1 }
    }

## Tests

Formatting as GeographicLib's `DMS::Encode` does (rounding, carries,
zero fill, hemispheres), and parsing as `DMS::Decode` and
`DMS::DecodeLatLon` do, with the stricter choices above checked too.

    let near(a: Float64, b: Float64, tol: Float64): Boolean {
      (a - b).abs() <= tol
    }

    let angle(text: String): Float64 { (parseAngle(text) orelse panic()).degrees }

    let parseError(text: String): String {
      do { parseAngle(text); "ok" } catch (e) { e.message }
    }

    let pairError(text: String): String {
      do { parseLatLon(text); "ok" } catch (e) { e.message }
    }

    test("format: degrees, minutes, seconds, and hemispheres") {
      assert(formatLatitude(40.446195, dmsSeconds, 0) == "40°26′46″N");
      assert(formatLongitude(-79.948862, dmsSeconds, 1) == "079°56′55.9″W");
      assert(formatLatitude(-33.8688, dmsMinutes, 3) == "33°52.128′S");
      assert(formatLongitude(151.2093, dmsDegrees, 4) == "151.2093°E");
      assert(formatLatitude(5.5, dmsDegrees, 2) == "05.50°N");
      assert(formatAngle(-1.5, dmsMinutes, 0) == "-1°30′");
      assert(formatAngle(1.5, dmsDegrees, 0) == "2°");
      assert(formatAzimuth(-90.0, dmsSeconds, 0) == "270°00′00″");
      assert(formatAzimuth(0.0, dmsDegrees, 1) == "000.0°");
      assert(formatLongitude(190.0, dmsDegrees, 0) == "170°W");
      assert(formatAngle(NaN, dmsSeconds, 0) == "nan");
      assert(formatAngle(-Infinity, dmsSeconds, 0) == "-inf");
    }

    test("format: styles") {
      assert(formatLatitude(40.446195, dmsSeconds, 0, asciiMarks) == "40d26'46\"N");
      assert(formatLongitude(-79.948862, dmsSeconds, 3, colons) == "079:56:55.903W");
      assert(formatAngle(-1.5, dmsMinutes, 0, colons) == "-1:30");
    }

    test("format: rounding carries, never 60″") {
      // 59.99996″ rounds up, carrying into the minutes and degrees.
      assert(formatAngle(10.0 + 59.0 / 60.0 + 59.99996 / 3600.0, dmsSeconds, 1) == "11°00′00.0″");
      assert(formatAngle(10.0 + 59.0 / 60.0 + 59.99996 / 3600.0, dmsSeconds, 4) == "11°00′00.0000″");
      assert(formatAngle(10.0 + 59.0 / 60.0 + 59.99996 / 3600.0, dmsSeconds, 5) == "10°59′59.99996″");
      assert(formatLatitude(89.9999999, dmsMinutes, 2) == "90°00.00′N");
      assert(formatAngle(0.99999999, dmsDegrees, 3) == "1.000°");
      // Exact ties go to even, as C's printf does.
      assert(formatAngle(0.125, dmsDegrees, 2) == "0.12°");
      assert(formatAngle(0.375, dmsDegrees, 2) == "0.38°");
      // 1.005 is a little less than 1.005 in binary, so it rounds down.
      assert(formatAngle(1.005, dmsDegrees, 2) == "1.00°");
      // Precision is capped where a double runs out of digits.
      assert(formatAngle(1.0 / 3.0, dmsDegrees, 20) == "0.333333333333333°");
      assert(formatAngle(1.0 / 3.0, dmsSeconds, 20) == "0°20′00.00000000000″");
      // Every digit is exact, at the cap and for large values.
      assert(formatLatitude(40.446195, dmsDegrees, 20) == "40.446195000000003°N");
      assert(formatAngle(1.2345678901234567e20, dmsDegrees, 0) == "123456789012345667584°");
      assert(formatAngle(-1.0e22, dmsMinutes, 1) == "-10000000000000000000000°00.0′");
      // Negative zero keeps its sign, as GeographicLib's does.
      assert(formatLatitude(-0.0, dmsDegrees, 0) == "00°S");
    }

    test("parse: forms of one angle") {
      assert(angle("40°26′46″N") == 40.0 + (26.0 + 46.0 / 60.0) / 60.0);
      assert(angle("40d26'46\"S") == -(40.0 + (26.0 + 46.0 / 60.0) / 60.0));
      assert(angle("W 79°58.933'") == -(79.0 + 58.933 / 60.0));
      assert(angle("-40.446195") == -40.446195);
      assert(angle("+5") == 5.0);
      assert(angle(".5") == 0.5);
      assert(angle("40:26:46") == 40.0 + (26.0 + 46.0 / 60.0) / 60.0);
      assert(angle("40:30") == 40.5);
      assert(angle("40d30") == 40.5);
      assert(angle("40d30'15") == 40.0 + (30.0 + 15.0 / 60.0) / 60.0);
      assert(angle("40° 26′ 46″ N") == 40.0 + (26.0 + 46.0 / 60.0) / 60.0);
      assert(angle("  12.5e  ") == 12.5);
      assert(angle("30'") == 0.5);
      assert(angle("1.5″") == 1.5 / 3600.0);
      // Unicode lookalikes: the minus sign, º, ’, ”, and ''.
      assert(angle("\u{2212}12º30’") == -12.5);
      assert(angle("1d0'36”") == 1.01);
      assert(angle("1d0'36''") == 1.01);
      let a = parseAngle("12N") orelse panic();
      assert(a.hemisphere == "N");
      assert((parseAngle("12") orelse panic()).hemisphere == "");
    }

    test("parse: nan and inf, as formatting writes them") {
      assert(isNan(angle("nan")) && isNan(angle("NaN")) && isNan(angle(" -nan ")));
      assert(angle("inf") == Infinity && angle("-inf") == -Infinity);
      assert(angle("+Infinity") == Infinity && angle("\u{2212}INF") == -Infinity);
      assert((parseAngle("inf") orelse panic()).hemisphere == "");
      for (let v of [NaN, Infinity, -Infinity]) {
        let s = formatLongitude(v, dmsSeconds, 0);
        let back = angle(s);
        assert(if (isNan(v)) { isNan(back) } else { back == v }) { s }
      }
      // Only these words, alone: no hemisphere, no other spellings.
      assert(parseError("infN") == "unexpected character at 0");
      assert(parseError("N inf") == "unexpected character at 2");
      assert(parseError("nanx") == "unexpected character at 1");
      assert(parseError("1.#INF") == "unexpected character at 2");
      // A pair may be NaN, but an infinity is out of range.
      let p = parseLatLon("nan nan") orelse panic();
      assert(isNan(p.lat) && isNan(p.lon));
      assert(pairError("inf, 10") == "latitude must be in [-90, 90]");
      assert(pairError("10, -inf") == "longitude must be in [-540, 540)");
    }

    test("parse: errors, with positions") {
      assert(parseError("") == "empty coordinate");
      assert(parseError("40°61′") == "minutes must be less than 60 at 3");
      assert(parseError("40°20′60.5″") == "seconds must be less than 60 at 6");
      assert(parseError("40.5°20′") == "only the last component may have a fraction at 0");
      assert(parseError("N40S") == "more than one hemisphere at 3");
      assert(parseError("-40N") == "a sign and a hemisphere together at 3");
      assert(parseError("40°20°") == "repeated or misordered component at 5");
      assert(parseError("40′20°") == "repeated or misordered component at 5");
      assert(parseError("40x") == "unexpected character at 2");
      assert(parseError("40:20d") == "unexpected character at 5");
      assert(parseError("1:2:3:4") == "too many components at 6");
      assert(parseError("--5") == "unexpected character at 1");
      assert(parseError("N") == "missing number at 1");
      assert(parseError("4:5:") == "missing number at 4");
      assert(parseError("4:5: N") == "missing number at 4");
    }

    test("parse pairs: order, hemispheres, ranges") {
      var p = parseLatLon("40°26′46″N 79°58′56″W") orelse panic();
      assert(near(p.lat, 40.446111111, 1.0e-9) && near(p.lon, -79.982222222, 1.0e-9));
      // Hemispheres decide, whichever comes first.
      p = parseLatLon("79°58′56″W, 40°26′46″N") orelse panic();
      assert(near(p.lat, 40.446111111, 1.0e-9) && near(p.lon, -79.982222222, 1.0e-9));
      p = parseLatLon("N40 26.767 W79 58.933") orelse panic();
      assert(near(p.lat, 40.0 + 26.767 / 60.0, 1.0e-12) && near(p.lon, -(79.0 + 58.933 / 60.0), 1.0e-12));
      // Without them, the function's name says the order.
      p = parseLatLon("40.446, -79.982") orelse panic();
      assert(p.lat == 40.446 && p.lon == -79.982);
      p = parseLonLat("-79.982 40.446") orelse panic();
      assert(p.lat == 40.446 && p.lon == -79.982);
      // One letter is enough to place both.
      p = parseLatLon("79.982W 40.446") orelse panic();
      assert(p.lat == 40.446 && p.lon == -79.982);
      p = parseLatLon("40.446 79.982W") orelse panic();
      assert(p.lat == 40.446 && p.lon == -79.982);
      // Longitudes are reduced to [-180, 180].
      assert((parseLatLon("10, 200") orelse panic()).lon == -160.0);
      assert(pairError("40N, 50S") == "both are latitudes");
      assert(pairError("40E 50W") == "both are longitudes");
      assert(pairError("91, 0") == "latitude must be in [-90, 90]");
      assert(pairError("0, 540") == "longitude must be in [-540, 540)");
      assert(pairError("40.446") == "expected two coordinates");
      assert(pairError("1 2 3") == "expected two coordinates");
      assert(pairError("1, 2x") == "unexpected character at 4");
    }

    test("round trips") {
      let values = [0.0, 1.0e-7, 12.345678, -45.999999999, 89.99999, -179.5, 33.33333333333];
      for (let v of values) {
        let s = formatAngle(v, dmsSeconds, 6);
        assert(near(angle(s), v, 0.5e-6 / 3600.0)) { s }
        let m = formatAngle(v, dmsMinutes, 8);
        assert(near(angle(m), v, 0.5e-8 / 60.0)) { m }
        let d = formatAngle(v, dmsDegrees, 12);
        assert(near(angle(d), v, 0.5e-12)) { d }
        let c = formatAngle(v, dmsSeconds, 4, colons);
        assert(near(angle(c), v, 0.5e-4 / 3600.0)) { c }
        let lat = v.max(-90.0).min(90.0);
        let pair = "${formatLatitude(lat, dmsSeconds, 5)} ${formatLongitude(v, dmsSeconds, 5)}";
        let back = parseLatLon(pair) orelse panic();
        assert(near(back.lat, lat, 1.0e-8) && near(back.lon, v, 1.0e-8)) { pair }
      }
    }

### Against GeographicLib's own code

`dms-cases.temper.md`, generated from GeographicLib's JavaScript DMS:
every formatted string must match exactly, and every parsed value to
within two ulps (GeographicLib sums the components in another
order), with the deliberate differences noted in the cases.

    let glibMarks = { class: DmsStyle, degree: "°", minute: "'", second: "\"" };
    let caseStyles = [glibMarks, unicodeMarks, asciiMarks, colons];
    let caseUnits = [dmsDegrees, dmsMinutes, dmsSeconds];

    let formatCase(c: DmsFormatCase): String {
      let style = caseStyles[c.style];
      let unit = caseUnits[c.trailing];
      if (c.kind == 1) {
        formatLatitude(c.value, unit, c.precision, style)
      } else if (c.kind == 2) {
        formatLongitude(c.value, unit, c.precision, style)
      } else if (c.kind == 3) {
        formatAzimuth(c.value, unit, c.precision, style)
      } else {
        formatAngle(c.value, unit, c.precision, style)
      }
    }

    let hemisphereKind(h: String): String {
      if (h == "N" || h == "S") { "lat" } else if (h == "E" || h == "W") { "lon" } else { "" }
    }

    let sameAngle(a: Float64, b: Float64): Boolean {
      if (isNan(b)) {
        isNan(a)
      } else if (isZero(b) || !isFinite(b)) {
        a == b && signBit(a) == signBit(b)
      } else { near(a, b, 4.5e-16 * b.abs()) }
    }

The first failures, for an assertion's message.

    let summary(failures: List<String>): String {
      let n = failures.length;
      let shown = failures.slice(0, n.min(20)).join("; ") { (s: String): String => s };
      "${n.toString()} failed: ${shown}"
    }

    test("format: as GeographicLib's DMS") {
      let failures = new ListBuilder<String>();
      for (let c of dmsFormatCases) {
        let got = formatCase(c);
        if (got != c.expected) {
          failures.add("${c.kind.toString()} ${c.value.toString()} ${c.trailing.toString()} ${c.precision.toString()} ${c.style.toString()}: ${got}, not ${c.expected}");
        }
      }
      assert(failures.length == 0) { summary(failures.toList()) }
    }

    test("parse: as GeographicLib's DMS") {
      let failures = new ListBuilder<String>();
      for (let c of dmsParseCases) {
        let got = do {
          let a = parseAngle(c.text);
          if (!c.ok) {
            "${a.degrees.toString()}, not an error"
          } else if (!sameAngle(a.degrees, c.degrees) || hemisphereKind(a.hemisphere) != c.hemisphere) {
            "${a.degrees.toString()} ${a.hemisphere}, not ${c.degrees.toString()} ${c.hemisphere}"
          } else { "" }
        } catch (e) {
          if (c.ok) { "an error, not ${c.degrees.toString()}" } else { "" }
        };
        if (got != "") { failures.add("[${c.text}]: ${got}"); }
      }
      assert(failures.length == 0) { summary(failures.toList()) }
    }

    test("parse pairs: as GeographicLib's DMS") {
      let failures = new ListBuilder<String>();
      for (let c of dmsPairCases) {
        let got = do {
          let p = if (c.lonFirst) { parseLonLat(c.text) } else { parseLatLon(c.text) };
          if (!c.ok) {
            "${p.lat.toString()} ${p.lon.toString()}, not an error"
          } else if (!sameAngle(p.lat, c.lat) || !sameAngle(p.lon, c.lon)) {
            "${p.lat.toString()} ${p.lon.toString()}, not ${c.lat.toString()} ${c.lon.toString()}"
          } else { "" }
        } catch (e) {
          if (c.ok) { "an error" } else { "" }
        };
        if (got != "") { failures.add("[${c.text}] ${c.lonFirst.toString()}: ${got}"); }
      }
      assert(failures.length == 0) { summary(failures.toList()) }
    }
