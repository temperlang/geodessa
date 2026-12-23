# Geohash

Gustavo Niemeyer's geohash (2008, public domain): a point as a short
string, each letter naming one of 32 subcells of the cell before, so a
shared prefix means nearby. It bisects longitude and latitude in turn,
longitude first, a 1 bit for the upper half (a point on a midpoint goes
up), and spells each five bits with a letter of
`0123456789bcdefghjkmnpqrstuvwxyz`. Every step is exact in Float64, so
the letters and bounds are the same on every backend, bit for bit.

Lengths run from 1 to 22 letters (22 is about a nanometer). Decoding
accepts upper case too.

    export class InvalidGeohash(public message: String) extends GeodessaError {}

    let geohashLetters = [
      "0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "b", "c", "d", "e", "f", "g",
      "h", "j", "k", "m", "n", "p", "q", "r", "s", "t", "u", "v", "w", "x", "y", "z",
    ];

    let geohashMaxLength = 22;

## Cells

A geohash's cell: its bounds in degrees, and its center as `latitude`
and `longitude`.

    export class GeohashCell(
      public south: Float64,
      public west: Float64,
      public north: Float64,
      public east: Float64,
    ) {
      public get latitude(): Float64 { (south + north) / 2.0 }
      public get longitude(): Float64 { (west + east) / 2.0 }
    }

## Encoding

The geohash of `length` letters (clamped to 1 to 22) for a point. A
longitude outside [-180, 180] wraps; a latitude outside [-90, 90], or
NaN, gives the empty string.

    export let geohashEncode(latitude: Float64, longitude: Float64, length: Int): String {
      if (isNan(latFix(latitude)) || !isFinite(longitude)) { return ""; }
      let n = length.max(1).min(geohashMaxLength);
      let lon = angNormalize(longitude);
      var latLo = -90.0;
      var latHi = 90.0;
      var lonLo = -180.0;
      var lonHi = 180.0;
      var even = true;
      let out = new StringBuilder();
      for (var i = 0; i < n; i += 1) {
        var letter = 0;
        for (var b = 0; b < 5; b += 1) {
          letter = letter * 2;
          if (even) {
            let mid = (lonLo + lonHi) / 2.0;
            if (lon >= mid) {
              letter += 1;
              lonLo = mid;
            } else {
              lonHi = mid;
            }
          } else {
            let mid = (latLo + latHi) / 2.0;
            if (latitude >= mid) {
              letter += 1;
              latLo = mid;
            } else {
              latHi = mid;
            }
          }
          even = !even;
        }
        out.append(geohashLetters[letter]);
      }
      out.toString()
    }

## Decoding

The cell a geohash names, or an `InvalidGeohash` naming the first bad
letter's position (counting code points from 0).

    export let geohashDecode(hash: String): GeohashCell throws GeodessaError {
      if (hash.isEmpty) { throw new InvalidGeohash("empty geohash"); }
      var latLo = -90.0;
      var latHi = 90.0;
      var lonLo = -180.0;
      var lonHi = 180.0;
      var even = true;
      var position = 0;
      var i = String.begin;
      while (hash.hasIndex(i)) {
        let letter = letterValue(hash[i]);
        if (letter < 0 || position >= geohashMaxLength) {
          throw new InvalidGeohash("invalid geohash letter at ${position.toString()}");
        }
        for (var b = 4; b >= 0; b -= 1) {
          let up = ((letter >> b) & 1) == 1;
          if (even) {
            let mid = (lonLo + lonHi) / 2.0;
            if (up) { lonLo = mid; } else { lonHi = mid; }
          } else {
            let mid = (latLo + latHi) / 2.0;
            if (up) { latLo = mid; } else { latHi = mid; }
          }
          even = !even;
        }
        position += 1;
        i = hash.next(i);
      }
      new GeohashCell(latLo, lonLo, latHi, lonHi)
    }

    let letterValue(c0: Int): Int {
      // Upper case to lower.
      let c = if (c0 >= 65 && c0 <= 90) { c0 + 32 } else { c0 };
      for (var k = 0; k < 32; k += 1) {
        if (geohashLetters[k][String.begin] == c) { return k; }
      }
      -1
    }

## Neighbors

The cell of the same length `north` cells north and `east` cells east
(each -1, 0, or 1, or more), wrapping around the antimeridian, or the
empty string past a pole. Exact, since the cell's center plus whole
cells is.

    export let geohashNeighbor(hash: String, north: Int, east: Int): String throws GeodessaError {
      let c = try geohashDecode(hash);
      let lat = c.latitude + north.toFloat64() * (c.north - c.south);
      if (lat > 90.0 || lat < -90.0) { return ""; }
      var lon = c.longitude + east.toFloat64() * (c.east - c.west);
      lon = angNormalize(lon);
      geohashEncode(lat, lon, hash.countBetween(String.begin, hash.end))
    }

The eight neighbors, north first and then clockwise, leaving out any
past a pole.

    export let geohashNeighbors(hash: String): List<String> throws GeodessaError {
      let out = new ListBuilder<String>();
      let ns = [1, 1, 0, -1, -1, -1, 0, 1];
      let es = [0, 1, 1, 1, 0, -1, -1, -1];
      for (var k = 0; k < 8; k += 1) {
        let n = try geohashNeighbor(hash, ns[k], es[k]);
        if (n != "") { out.add(n); }
      }
      out.toList()
    }

## Tests

Published examples, then the [generated cases](geohash-cases.temper.md)
from an independent implementation, which must match exactly, letters
and bounds alike, on every backend.

    class GeohashCase(
      public lat: Float64,
      public lon: Float64,
      public length: Int,
      public hash: String,
      public south: Float64,
      public west: Float64,
      public north: Float64,
      public east: Float64,
      public neighbors: List<String>,
    ) {}

    let near(a: Float64, b: Float64, tol: Float64): Boolean {
      (a - b).abs() <= tol
    }

    let decoded(hash: String): GeohashCell { geohashDecode(hash) orelse panic() }

    let neighborsText(hash: String): String {
      let b = new StringBuilder();
      for (let n of geohashNeighbors(hash) orelse panic()) {
        b.append(n);
        b.append(",");
      }
      b.toString()
    }

    test("published examples") {
      // Wikipedia's "Geohash" article: Niemeyer's own example, and its
      // worked example.
      assert(geohashEncode(57.64911, 10.40744, 11) == "u4pruydqqvj");
      assert(geohashEncode(42.6, -5.6, 5) == "ezs42");
      let c = decoded("ezs42");
      assert(near(c.latitude, 42.605, 1.0e-3) && near(c.longitude, -5.603, 1.0e-3));
      // Redis's GEOHASH documentation: Palermo and Catania, whose 52-bit
      // hashes agree with these in their first ten letters.
      assert(geohashEncode(38.115556, 13.361389, 10) == "sqc8b49rny");
      assert(geohashEncode(37.502669, 15.087269, 10) == "sqdtr74hyu");
      // Null Island, the top corner, and the bottom corner.
      assert(geohashEncode(0.0, 0.0, 12) == "s00000000000");
      assert(geohashEncode(90.0, 180.0, 6) == "zzzzzz");
      assert(geohashEncode(-90.0, -180.0, 6) == "000000");
    }

    test("generated cases: encode, bounds, neighbors") {
      for (let k of geohashCases) {
        let h = geohashEncode(k.lat, k.lon, k.length);
        assert(h == k.hash) { "${k.lat.toString()}, ${k.lon.toString()}: ${h} != ${k.hash}" }
        let c = decoded(h);
        assert(c.south == k.south && c.west == k.west && c.north == k.north && c.east == k.east) { h }
        assert(c.south <= k.lat && k.lat <= c.north && c.west <= k.lon && k.lon <= c.east) { h }
        let nb = geohashNeighbors(h) orelse panic();
        for (var i = 0; i < 8; i += 1) {
          let want = k.neighbors[i];
          let got = geohashNeighbor(h, directionNorth[i], directionEast[i]) orelse panic();
          assert(got == want) { "${h} ${i.toString()}: ${got} != ${want}" }
        }
        var count = 0;
        for (let w of k.neighbors) { if (w != "") { count += 1; } }
        assert(nb.length == count) { h }
      }
    }

    let directionNorth = [1, 1, 0, -1, -1, -1, 0, 1];
    let directionEast = [0, 1, 1, 1, 0, -1, -1, -1];

    test("decode: centers, case, and errors") {
      let c = decoded("u4pruydqqvj");
      assert(near(c.latitude, 57.64911, 1.0e-6) && near(c.longitude, 10.40744, 1.0e-6));
      assert(c.latitude == (c.south + c.north) / 2.0);
      assert(decoded("EZS42").north == decoded("ezs42").north);
      assert(neighborsText("s") == "u,v,t,m,k,7,e,g,");
      // Past the north pole, there's no neighbor.
      assert(neighborsText("zzz") == "bpb,bp8,zzx,zzw,zzy,");
      var message = do { geohashDecode("ezs4a"); "ok" } catch (e) { e.message };
      assert(message == "invalid geohash letter at 4") { message }
      message = do { geohashDecode(""); "ok" } catch (e) { e.message };
      assert(message == "empty geohash") { message }
      message = do { geohashNeighbor("ezsi2", 1, 0); "ok" } catch (e) { e.message };
      assert(message == "invalid geohash letter at 3") { message }
    }

    test("encode clamps its length, and refuses bad points") {
      assert(geohashEncode(42.6, -5.6, 0) == "e");
      assert(geohashEncode(42.6, -5.6, 30).countBetween(String.begin, geohashEncode(42.6, -5.6, 30).end) == 22);
      // Longitudes wrap; latitudes outside [-90, 90] and NaN give "".
      assert(geohashEncode(42.6, 354.4, 5) == "ezs42");
      assert(geohashEncode(91.0, 0.0, 5) == "");
      assert(geohashEncode(NaN, 0.0, 5) == "");
    }
