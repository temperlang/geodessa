# TMcoords conformance

A sample of Karney's test set for the transverse Mercator projection,
on WGS84 with UTM's k0 of 0.9996: 330 points from
[the generated cases](tmcoords-cases.temper.md), out to 90° from the
central meridian. The set's values come from the exact projection in
high-precision arithmetic, so they measure the error of Geodessa's
sixth-order Krüger series, both ways, by how far each point is from
the central meridian (its reference `|x|`): positions in meters on the
ground, the convergence in degrees, and the scale's relative error.

Going back from the map, the convergence is ill-conditioned near the
poles, as the longitude is: it's about the longitude there, which a
point a micrometer from the pole gets only to the precision of a
northing near 10⁷ m in a double. So its error is weighted by cos(lat),
which makes it the angle's error at the equator's scale, as the
reverse position's error weights the longitude's.

    class TmBin(
      public maxX: Float64,
      public position: Float64,
      public convergence: Float64,
      public scale: Float64,
    ) {
      public var count: Int = 0;
      public var forward: Float64 = 0.0;
      public var reverse: Float64 = 0.0;
      public var gotConvergence: Float64 = 0.0;
      public var gotScale: Float64 = 0.0;
    }

The limits cover the largest errors in the whole test set's 258,000
standard points, not just the sample's, with room for hosts' `sin`,
`cos`, and `atan2`, which differ by an ulp or so. Within 3,900 km,
where Karney gives the series' error as about 5 nm (the full set's
largest is 4.4 nm), they're 10 nm for positions, 10⁻¹² degrees for
the convergence, and 10⁻¹⁴ for the scale's relative error. Beyond, the
series degrades fast: the full set's largest position errors are 16 nm
out to 5,000 km, 0.9 µm to 7,000 km, and 0.6 mm to 10,000 km, then 5
cm to 12,000 km, 4 m to 14,000 km, 400 m to 16,000 km, and 50 km to
18,000 km. Past 10,000 km the errors are only logged: near the
equator 90° from the central meridian, where the exact projection
has a branch point at (1 − e) 90° and reaches 26,000 km, the series
is useless, and infinite or NaN at 90° itself.

    let tmcoordsBins(): List<TmBin> {
      [
        new TmBin(1000.0e3, 10.0e-9, 1.0e-12, 1.0e-14),
        new TmBin(2500.0e3, 10.0e-9, 1.0e-12, 1.0e-14),
        new TmBin(3900.0e3, 10.0e-9, 1.0e-12, 1.0e-14),
        new TmBin(5000.0e3, 30.0e-9, 5.0e-12, 1.0e-13),
        new TmBin(7000.0e3, 2.0e-6, 3.0e-10, 5.0e-12),
        new TmBin(10000.0e3, 1.0e-3, 2.0e-7, 3.0e-9),
        new TmBin(Infinity, Infinity, Infinity, Infinity),
      ]
    }

An error, NaN counting as infinite.

    let tmcoordsError(x: Float64): Float64 { if (isNan(x)) { Infinity } else { x } }

    let measureTmcoords(bins: List<TmBin>, cases: List<List<Float64>>): Void {
      let tm = wgs84.transverseMercator(0.9996) orelse panic();
      for (let v of cases) {
        var i = 0;
        while (!(v[2].abs() < bins[i].maxX) && i < bins.length - 1) { i += 1; }
        let bin = bins[i];
        bin.count += 1;
        let f = tm.forward(0.0, new LatLon(v[0], v[1]));
        bin.forward = bin.forward.max(tmcoordsError(hypot(f.map.x - v[2], f.map.y - v[3])));
        let r = tm.reverse(0.0, new MapPoint(v[2], v[3]));
        bin.reverse = bin.reverse.max(tmcoordsError(groundError(wgs84, r.point, v[0], v[1])));
        bin.gotConvergence = bin.gotConvergence
          .max(tmcoordsError(angDiff(f.convergence, v[4]).s.abs()))
          .max(tmcoordsError(angDiff(r.convergence, v[4]).s.abs() * sincosd(v[0]).c));
        bin.gotScale = bin.gotScale
          .max(tmcoordsError((f.scale / v[5] - 1.0).abs()))
          .max(tmcoordsError((r.scale / v[5] - 1.0).abs()));
      }
    }

A test fails if any error passes its bin's limit, and logs the largest
errors of each bin either way (shown by `temper test -v`).

    test("transverse Mercator against Karney's test set") {
      let bins = tmcoordsBins();
      for (let cases of [
          tmcoordsRandom, tmcoordsCentralMeridian, tmcoordsEquator, tmcoordsEdge,
          tmcoordsNearPole, tmcoordsNearOrigin, tmcoordsNearEdgeEquator, tmcoordsNearBranchPoint,
      ]) {
        measureTmcoords(bins, cases);
      }
      var count = 0;
      var failures = "";
      for (let bin of bins) {
        count += bin.count;
        let summary = "TMcoords |x| < ${(bin.maxX / 1000.0).toString()} km (${bin.count.toString()}): forward ${bin.forward.toString()} m, reverse ${bin.reverse.toString()} m, convergence ${bin.gotConvergence.toString()}°, scale ${bin.gotScale.toString()}";
        console.log(summary);
        if (!(bin.forward <= bin.position && bin.reverse <= bin.position && bin.gotConvergence <= bin.convergence && bin.gotScale <= bin.scale)) {
          failures = "${failures}${summary}\n";
        }
      }
      assert(count == 330) { count.toString() }
      assert(failures == "") { failures }
    }
