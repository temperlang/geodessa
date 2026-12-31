# Geohash: covering boxes

The geohash cells of one length that cover a box, for finding what's
nearby with prefix or range queries. A box is closed: every point in
it, edges included, has its geohash among the cells, and every cell
holds a point of the box. A box whose west edge is east of its east
edge crosses the antimeridian, and one 360° or more wide goes all the
way around; edges past ±180 wrap. The cells come sorted, which is also
the geohashes' own Z order, so neighbors in the list are often
neighbors on the map and runs of them share prefixes.

The cells along each axis double with every bit, so covers grow fast:
a box 1° on a side takes about 4 cells of length 3, 25 of length 4,
600 of length 5, and 17,000 of length 6. Each call says how many it
may make.

## Covers

The cells of `length` letters (clamped to 1 to 22) covering `bounds`,
or an `InvalidGeohash` if there'd be more than `maxCells`, or if the
box's latitudes are outside [-90, 90], south above north, or any edge
isn't finite.

    export let geohashCover(bounds: LatLonBounds, length: Int, maxCells: Int): List<String> throws GeodessaError {
      let box = try coverBox(bounds, length.max(1).min(geohashMaxLength), maxCells);
      let out = new ListBuilder<String>();
      if (!coverWalk(box, out, "", 0, 0, -90.0, 90.0, -180.0, 180.0)) {
        throw new InvalidGeohash("more than ${maxCells.toString()} geohash cells");
      }
      out.toList()
    }

The longest length, from 1 to 22, whose cover has at most `maxCells`
cells, or 0 if even one letter needs more, or the box is bad. The cover
only grows with length, so this is where it first gets too big.

    export let geohashCoverLength(bounds: LatLonBounds, maxCells: Int): Int {
      var best = 0;
      for (var length = 1; length <= geohashMaxLength; length += 1) {
        let box = coverBox(bounds, length, maxCells) orelse break;
        if (!coverWalk(box, new ListBuilder<String>(), "", 0, 0, -90.0, 90.0, -180.0, 180.0)) {
          break;
        }
        best = length;
      }
      best
    }

A box made ready: its latitudes, and one or two longitude ranges.

    class CoverBox(
      public south: Float64,
      public north: Float64,
      public west: Float64,
      public east: Float64,
      // Across the antimeridian: [west, 180] and [-180, east].
      public wraps: Boolean,
      public bits: Int,
      public maxCells: Int,
    ) {

Whether a cell's span meets the box's, where a cell holds its low edge
but not its high one, unless that's the top (90, or 180), as
`geohashEncode` puts them.

      public meetsLat(lo: Float64, hi: Float64): Boolean {
        lo <= north && (south < hi || hi == 90.0)
      }

      public meetsLon(lo: Float64, hi: Float64): Boolean {
        let top = hi == 180.0;
        if (wraps) {
          (lo <= 180.0 && (west < hi || top)) || (lo <= east && (-180.0 < hi || top))
        } else {
          lo <= east && (west < hi || top)
        }
      }
    }

    let coverBox(bounds: LatLonBounds, length: Int, maxCells: Int): CoverBox throws GeodessaError {
      let south = latFix(bounds.south);
      let north = latFix(bounds.north);
      let w = bounds.west;
      let e = bounds.east;
      if (isNan(south) || isNan(north) || south > north || !isFinite(w) || !isFinite(e)) {
        throw new InvalidGeohash("box latitudes outside [-90, 90], south above north, or not finite");
      }
      let bits = length * 5;
      if (e - w >= 360.0) { return new CoverBox(south, north, -180.0, 180.0, false, bits, maxCells); }
      let west = angNormalize(w);
      let east = angNormalize(e);
      new CoverBox(south, north, west, east, west > east, bits, maxCells)
    }

Down the cells a bit at a time, longitude first, the low half first,
so the cells come out sorted, skipping halves that miss the box, and
adding each whole cell to `out`; false once there'd be too many.

    let coverWalk(
      box: CoverBox,
      out: ListBuilder<String>,
      prefix: String,
      letter: Int,
      bit: Int,
      latLo: Float64,
      latHi: Float64,
      lonLo: Float64,
      lonHi: Float64,
    ): Boolean {
      if (bit == box.bits) {
        if (out.length >= box.maxCells) { return false; }
        out.add(prefix);
        return true;
      }
      for (var up = 0; up < 2; up += 1) {
        let v = letter * 2 + up;
        let ends = (bit + 1) % 5 == 0;
        let p = if (ends) { "${prefix}${geohashLetters[v]}" } else { prefix };
        let l = if (ends) { 0 } else { v };
        if (bit % 2 == 0) {
          let mid = (lonLo + lonHi) / 2.0;
          let lo = if (up == 1) { mid } else { lonLo };
          let hi = if (up == 1) { lonHi } else { mid };
          if (box.meetsLon(lo, hi) && !coverWalk(box, out, p, l, bit + 1, latLo, latHi, lo, hi)) {
            return false;
          }
        } else {
          let mid = (latLo + latHi) / 2.0;
          let lo = if (up == 1) { mid } else { latLo };
          let hi = if (up == 1) { latHi } else { mid };
          if (box.meetsLat(lo, hi) && !coverWalk(box, out, p, l, bit + 1, lo, hi, lonLo, lonHi)) {
            return false;
          }
        }
      }
      true
    }

## Tests

The [generated cases](geohash-cover-cases.temper.md), from an
independent implementation that counts cell indexes, must match
exactly, cells and order alike.

    class GeohashCoverCase(
      public south: Float64,
      public west: Float64,
      public north: Float64,
      public east: Float64,
      public length: Int,
      public cells: List<String>,
    ) {}

    class GeohashCoverLengthCase(
      public south: Float64,
      public west: Float64,
      public north: Float64,
      public east: Float64,
      public lengths: List<Int>,
    ) {}

    let box(south: Float64, west: Float64, north: Float64, east: Float64): LatLonBounds {
      new LatLonBounds(new LatLon(south, west), new LatLon(north, east))
    }

    let joined(cells: List<String>): String {
      let b = new StringBuilder();
      for (let c of cells) {
        b.append(c);
        b.append(",");
      }
      b.toString()
    }

    let contains(cells: List<String>, h: String): Boolean {
      for (let c of cells) {
        if (c == h) { return true; }
      }
      false
    }

    test("generated cover cases") {
      for (let k of geohashCoverCases) {
        let b = box(k.south, k.west, k.north, k.east);
        let got = joined(geohashCover(b, k.length, k.cells.length) orelse panic());
        let want = joined(k.cells);
        assert(got == want) { "${k.length.toString()}: ${got} != ${want}" }
        // One fewer cell allowed is too few.
        let message = do { geohashCover(b, k.length, k.cells.length - 1); "ok" } catch (e) { e.message };
        assert(message == "more than ${(k.cells.length - 1).toString()} geohash cells") { message }
      }
      for (let k of geohashCoverLengthCases) {
        let b = box(k.south, k.west, k.north, k.east);
        for (var i = 0; i < geohashCoverLimits.length; i += 1) {
          let got = geohashCoverLength(b, geohashCoverLimits[i]);
          assert(got == k.lengths[i]) { "${geohashCoverLimits[i].toString()}: ${got.toString()} != ${k.lengths[i].toString()}" }
        }
      }
    }

    test("cover: every cell meets the box, and the box's points are in") {
      let b = box(51.28, -0.51, 51.69, 0.33);
      let cells = geohashCover(b, 5, 1000) orelse panic();
      for (let lat of [51.28, 51.4, 51.69]) {
        for (let lon of [-0.51, 0.0, 0.33]) {
          let h = geohashEncode(new LatLon(lat, lon), 5);
          assert(contains(cells, h)) { h }
        }
      }
      for (let c of cells) {
        let d = decoded(c);
        assert(d.south <= 51.69 && d.north >= 51.28 && d.west <= 0.33 && d.east >= -0.51) { c }
      }
    }

    test("cover: the README's example") {
      let soho = box(51.51, -0.14, 51.52, -0.13);
      assert(geohashCoverLength(soho, 16) == 6);
      assert(joined(geohashCover(soho, 6, 16) orelse panic()) == "gcpvhc,gcpvhf,gcpvj1,gcpvj4,");
      assert((geohashCover(soho, 7, 1000) orelse panic()).length > 16);
    }

    test("cover: lengths clamp, and bad boxes throw") {
      assert(joined(geohashCover(box(42.6, -5.6, 42.6, -5.6), 0, 1) orelse panic()) == "e,");
      let longest = (geohashCover(box(42.6, -5.6, 42.6, -5.6), 30, 1) orelse panic())[0];
      assert(longest.countBetween(String.begin, longest.end) == 22);
      let bad = "box latitudes outside [-90, 90], south above north, or not finite";
      for (let b of [
        box(10.0, 0.0, 5.0, 1.0), box(-91.0, 0.0, 0.0, 1.0), box(0.0, 0.0, 91.0, 1.0),
        box(NaN, 0.0, 1.0, 1.0), box(0.0, NaN, 1.0, 1.0), box(0.0, 0.0, 1.0, Infinity),
      ]) {
        let message = do { geohashCover(b, 3, 100); "ok" } catch (e) { e.message };
        assert(message == bad) { message }
        assert(geohashCoverLength(b, 100) == 0);
      }
      // No cells allowed, or fewer than one letter needs.
      assert(geohashCoverLength(box(0.0, 0.0, 1.0, 1.0), 0) == 0);
      let message = do { geohashCover(box(0.0, 0.0, 1.0, 1.0), 1, 0); "ok" } catch (e) { e.message };
      assert(message == "more than 0 geohash cells") { message }
    }
