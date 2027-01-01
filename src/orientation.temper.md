# Orientation

Which way three points in the plane turn, decided exactly: the sign of
`(ax - cx)(by - cy) - (ay - cy)(bx - cx)`, positive when `a`, `b`, `c`
turn counterclockwise (`c` left of the line from `a` to `b`, with x
east and y north), negative when they turn clockwise, and zero only
when they're exactly on a line. Computed plainly in floating point, it
comes out wrong for points within rounding of a line: of the wrong
sign, or zero for points off it, or not zero for points on it, so a
point on an edge can be inside, and a ring can wind the wrong way.

`orient2d` follows Shewchuk's adaptive predicates ("Adaptive Precision
Floating-Point Arithmetic and Fast Robust Geometric Predicates", 1997):
the plain formula, trusted when it's farther from zero than its
rounding error can reach, which is nearly always; otherwise the exact
value, as a sum of Float64s that don't overlap, by error-free sums and
products. It needs only IEEE arithmetic, rounded to nearest, which
every backend has, and no fused multiply-add; but it comes out the same
if a compiler fuses a multiply and an add, as C++ compilers may on
hardware that has them: Dekker's split is written as `a * 2^27 + a`,
whose product is exact, and so are the other products a fused
multiply-add could take in. Exact unless products underflow, which
takes differences below about 10^-140; NaN gives NaN.

The result's sign is exact, and its value is the determinant, to
within rounding: twice the signed area of the triangle.

    let orient2d(ax: Float64, ay: Float64, bx: Float64, by: Float64, cx: Float64, cy: Float64): Float64 {
      let detLeft = (ax - cx) * (by - cy);
      let detRight = (ay - cy) * (bx - cx);
      let det = detLeft - detRight;
      // With the products' signs different, or either zero, the
      // difference's sign is right as it is.
      var detSum = 0.0;
      if (detLeft > 0.0) {
        if (!(detRight > 0.0)) { return det; }
        detSum = detLeft + detRight;
      } else if (lt0(detLeft)) {
        if (!lt0(detRight)) { return det; }
        detSum = -detLeft - detRight;
      } else {
        return det;
      }
      if (det.abs() >= ccwErrBoundA * detSum) { return det; }
      orient2dExact(ax, ay, bx, by, cx, cy)
    }

Shewchuk's bound on the plain formula's error, relative to `detSum`:
(3 + 16ε)ε, with ε = 2^-53.

    let epsilon = 1.1102230246251565e-16;
    let ccwErrBoundA = (3.0 + 16.0 * epsilon) * epsilon;

The determinant exactly: each difference as a rounded value and its
error, then each product of those parts as a rounded product and its
error, all summed into an expansion. The sign is its largest
component's, and the value its components' sum.

    let orient2dExact(ax: Float64, ay: Float64, bx: Float64, by: Float64, cx: Float64, cy: Float64): Float64 {
      let acx = twoSum(ax, -cx);
      let bcy = twoSum(by, -cy);
      let acy = twoSum(ay, -cy);
      let bcx = twoSum(bx, -cx);
      let e = new ListBuilder<Float64>();
      addProducts(e, acx, bcy, 1.0);
      addProducts(e, acy, bcx, -1.0);
      expansionValue(e)
    }

`(x.s + x.c)(y.s + y.c)`, times `sign`, into `e`.

    let addProducts(e: ListBuilder<Float64>, x: SinCos, y: SinCos, sign: Float64): Void {
      addProduct(e, x.s, y.s * sign);
      if (!isZero(y.c)) { addProduct(e, x.s, y.c * sign); }
      if (!isZero(x.c)) {
        addProduct(e, x.c, y.s * sign);
        if (!isZero(y.c)) { addProduct(e, x.c, y.c * sign); }
      }
    }

    let addProduct(e: ListBuilder<Float64>, x: Float64, y: Float64): Void {
      let p = twoProduct(x, y);
      growExpansion(e, p.c);
      growExpansion(e, p.s);
    }

### Expansions

A number as a sum of Float64s, smallest first, whose bits don't
overlap, so the largest has the sum's sign. Adding `b` runs it up the
components by exact two-sums, keeping the nonzero errors (Shewchuk's
Grow-Expansion, with zeros dropped).

    let growExpansion(e: ListBuilder<Float64>, b: Float64): Void {
      var q = b;
      var k = 0;
      let n = e.length;
      for (var i = 0; i < n; i += 1) {
        let s = twoSum(q, e[i]);
        q = s.s;
        if (!isZero(s.c)) {
          e[k] = s.c;
          k += 1;
        }
      }
      while (e.length > k) { e.removeLast(); }
      if (!isZero(q)) { e.add(q); }
    }

The components' sum, which is within rounding of the expansion's value;
its largest component instead when rounding would change the sign.

    let expansionValue(e: ListBuilder<Float64>): Float64 {
      if (e.length == 0) { return 0.0; }
      var sum = 0.0;
      for (var i = 0; i < e.length; i += 1) { sum += e[i]; }
      let top = e[e.length - 1];
      if (signOf(sum) == signOf(top)) { sum } else { top }
    }

### Exact products

`x * y` as the rounded product `s` and its rounding error `c`, exactly,
by Dekker's method: each factor split into halves of 26 bits, whose
products are exact.

    let twoProduct(x: Float64, y: Float64): SinCos {
      let p = x * y;
      let xs = split(x);
      let ys = split(y);
      let err = xs.c * ys.c - (((p - xs.s * ys.s) - xs.c * ys.s) - xs.s * ys.c);
      new SinCos(p, err)
    }

Veltkamp's split: `x` as a high half `s` and a low half `c`, of 26 bits
each, `x = s + c`. The usual `(2^27 + 1) * x` is written as `x * 2^27 +
x`, whose product is exact, so fusing it into a multiply-add changes
nothing.

    let split(x: Float64): SinCos {
      let c = x * 134217728.0 + x;
      let big = c - x;
      let hi = c - big;
      new SinCos(hi, x - hi)
    }

The sign, as -1, 0, or 1, as IEEE compares: -0 is 0, and NaN is 0.

    let signOf(x: Float64): Int { if (isNan(x)) { 0 } else if (x > 0.0) { 1 } else if (lt0(x)) { -1 } else { 0 } }

## Tests

    test("orientation: plain cases") {
      assert(signOf(orient2d(0.0, 0.0, 1.0, 0.0, 0.0, 1.0)) == 1);
      assert(signOf(orient2d(0.0, 0.0, 0.0, 1.0, 1.0, 0.0)) == -1);
      assert(signOf(orient2d(0.0, 0.0, 1.0, 1.0, 2.0, 2.0)) == 0);
      assert(signOf(orient2d(1.0, 1.0, 1.0, 1.0, 5.0, -3.0)) == 0);
      assert(orient2d(0.0, 0.0, 2.0, 0.0, 0.0, 3.0) == 6.0);
      assert(signOf(-0.0) == 0 && signOf(NaN) == 0 && signOf(-1.0e-300) == -1);
      assert(isNan(orient2d(NaN, 0.0, 1.0, 0.0, 0.0, 1.0)));
    }

Points within rounding of a line, where the plain formula fails: on
the line y = x through (12, 12) and (24, 24), Kettner and others'
classroom example, the point (0.5 + 2^-53 · i, 0.5 + 2^-53 · j) is on it
when i = j, and on the left, counterclockwise, when j > i; and a line
y = 3x through points of different magnitudes, each exactly on it, but
whose differences round.

    test("orientation: within rounding of a line") {
      let u = 1.1102230246251565e-16;
      for (var i = 0; i < 12; i += 1) {
        for (var j = 0; j < 12; j += 1) {
          let want = if (j > i) { 1 } else if (j < i) { -1 } else { 0 };
          let px = 0.5 + u * i.toFloat64();
          let py = 0.5 + u * j.toFloat64();
          assert(signOf(orient2d(12.0, 12.0, 24.0, 24.0, px, py)) == want) { "${i.toString()} ${j.toString()}" }
          assert(signOf(orient2d(px, py, 12.0, 12.0, 24.0, 24.0)) == want) { "${i.toString()} ${j.toString()}" }
        }
      }
      // Each x has 51 bits or fewer, so 3x is exact.
      let xs = [1234.5000000000064, 3.051757812500007e-5, 0.7500000000000018, 98.76562500000034, 0.0009765625000000009];
      for (let ax of xs) {
        for (let bx of xs) {
          for (let cx of xs) {
            let o = orient2d(ax, 3.0 * ax, bx, 3.0 * bx, cx, 3.0 * cx);
            assert(isZero(o)) { "${ax.toString()} ${bx.toString()} ${cx.toString()}: ${o.toString()}" }
          }
        }
      }
    }

Cases from scripts/orientation.py (orientation-cases.temper.md), in
exact rational arithmetic: grids of points a few ulps apart near lines
through far points, as Shewchuk's and Kettner's figures have them, and
random points rounded from lines.

    test("orientation: generated cases") {
      let failures = new ListBuilder<String>();
      var count = 0;
      var grid: List<Float64> = [];
      var row = 0;
      for (let line of orientationCaseText.split("\n")) {
        if (line == "") { continue; }
        let v = line.split(" ");
        if (v[0] == "grid") {
          grid = v.slice(1, v.length).map { x => x.toFloat64() orelse panic() };
          row = 0;
        } else if (v[0] == "signs") {
          // Rows from j = 0 up; each character one i: + - or 0.
          let signs = v[1];
          var i = 0;
          for (let ch of signs) {
            let want = if (ch == char'+') { 1 } else if (ch == char'-') { -1 } else { 0 };
            let px = grid[0] + grid[2] * i.toFloat64();
            let py = grid[1] + grid[3] * row.toFloat64();
            let got = signOf(orient2d(px, py, grid[4], grid[5], grid[6], grid[7]));
            count += 1;
            if (got != want) { failures.add("grid ${grid[0].toString()} at ${i.toString()} ${row.toString()}: ${got.toString()}"); }
            i += 1;
          }
          row += 1;
        } else if (v[0] == "orient") {
          let n = v.slice(1, 7).map { x => x.toFloat64() orelse panic() };
          let want = v[7].toInt32() orelse panic();
          let got = signOf(orient2d(n[0], n[1], n[2], n[3], n[4], n[5]));
          count += 1;
          if (got != want) { failures.add("${line}: ${got.toString()}"); }
          // Any rotation of the points is the same turn, and a swap the other.
          if (signOf(orient2d(n[2], n[3], n[4], n[5], n[0], n[1])) != want || signOf(orient2d(n[2], n[3], n[0], n[1], n[4], n[5])) != -want) {
            failures.add("${line}: rotated or swapped");
          }
        }
      }
      assert(count > 10000) { count.toString() }
      let shown = failures.toList().slice(0, failures.length.min(10)).join("; ") { (s: String): String => s };
      assert(failures.length == 0) { "${failures.length.toString()} failures: ${shown}" }
    }
