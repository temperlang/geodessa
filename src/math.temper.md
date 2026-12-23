# Math helpers

Functions Temper's core doesn't have yet (hypot, cbrt, atanh, copysign,
IEEE remainder), and the careful degree helpers of Karney's
GeographicLib: they reduce angles exactly before calling `sin` and
`cos`, so `cos(90°)` is exactly 0 and a quarter turn stays a quarter
turn. All are pure Temper; hypot, cbrt, and atanh are candidates for
core.

Temper's `==` and `<` order Float64 for sorting: `-0.0 < 0.0`, `-0.0 !=
0.0`, and NaN equals itself and is above everything. IEEE comparisons,
which the algorithms here were written for, are spelled out where they
differ.

## Pairs

Two values at once: a sine and cosine, or a sum and its error.

    export class SinCos(public s: Float64, public c: Float64) {}

## Signs and zeros

    export let isZero(x: Float64): Boolean { x == 0.0 || x == -0.0 }

    export let isNan(x: Float64): Boolean { x == NaN }

    export let isFinite(x: Float64): Boolean {
      !(x == NaN || x == Infinity || x == -Infinity)
    }

Equality as IEEE says: the zeros are equal, and NaN equals nothing.

    export let ieeeEq(a: Float64, b: Float64): Boolean {
      if (isNan(a) || isNan(b)) { return false; }
      a == b || (isZero(a) && isZero(b))
    }

Whether the sign bit is set: true for -0.0, as Temper's `<` orders it
below 0.0, and false for NaN.

    export let signBit(x: Float64): Boolean { x < 0.0 }

`x < 0` and `x >= 0` as IEEE says, with -0.0 counted as zero.

    export let lt0(x: Float64): Boolean { x < 0.0 && !isZero(x) }
    export let ge0(x: Float64): Boolean { !lt0(x) && !isNan(x) }

The magnitude of `x` with the sign of `y`.

    export let copySign(x: Float64, y: Float64): Float64 {
      let m = x.abs();
      if (signBit(y)) { -m } else { m }
    }

    export let sq(x: Float64): Float64 { x * x }

## hypot, cbrt, and atanh

`sqrt(x² + y²)` without overflow or underflow in the squares, scaling
by the larger magnitude. An infinity wins over NaN, as C's `hypot` says.

    export let hypot(x: Float64, y: Float64): Float64 {
      var a = x.abs();
      var b = y.abs();
      if (a == Infinity || b == Infinity) { return Infinity; }
      if (isNan(a) || isNan(b)) { return NaN; }
      if (a < b) {
        let t = a;
        a = b;
        b = t;
      }
      if (isZero(a)) { return 0.0; }
      let r = b / a;
      a * (1.0 + r * r).sqrt()
    }

The real cube root: a first guess from `exp` and `log`, then one Newton
step, which makes it accurate to about an ulp, and exact for perfect
cubes like 27.

    export let cbrt(x: Float64): Float64 {
      if (isZero(x) || !isFinite(x)) { return x; }
      let m = x.abs();
      var y = (m.log() / 3.0).exp();
      y = y - (y * y * y - m) / (3.0 * y * y);
      let r = roundHalfUp(y);
      if (r * r * r == m) { y = r; }
      copySign(y, x)
    }

`log(1 + z)` accurate for small `z`, by Kahan's trick, since not every
host's `log1p` is (Lua has none, and Temper's fallback loses digits).

    let log1pKahan(z: Float64): Float64 {
      let u = 1.0 + z;
      if (u == 1.0) { z } else if (u == Infinity) { u } else { u.log() * z / (u - 1.0) }
    }

    export let atanh(x: Float64): Float64 {
      let y = x.abs();
      let r = 0.5 * log1pKahan(2.0 * y / (1.0 - y));
      copySign(r, x)
    }

The inverse hyperbolic sine, accurate for small `x` and without
overflow for large.

    export let asinh(x: Float64): Float64 {
      if (!isFinite(x)) { return x; }
      let y = x.abs();
      copySign(log1pKahan(y * (1.0 + y / (hypot(1.0, y) + 1.0))), x)
    }

## Elliptic integrals

Carlson's symmetric integrals R_F and R_D, by his duplication method
(B. C. Carlson, *Numerical computation of real or complex elliptic
integrals*, Numerical Algorithms 10, 1995), as GeographicLib's
`EllipticFunction` computes them: accurate to about an ulp for
nonnegative arguments, at most one of them zero (and `z` positive for
R_D), and NaN for NaN. They give the meridian distance exactly, for
any flattening.

    let tolRf = (3.0 * epsilon * 0.01).sqrt().sqrt().sqrt();
    let tolRd = (0.2 * epsilon * 0.01).sqrt().sqrt().sqrt();

    export let carlsonRf(x: Float64, y: Float64, z: Float64): Float64 {
      if (isNan(x) || isNan(y) || isNan(z)) { return NaN; }
      let a0 = (x + y + z) / 3.0;
      var an = a0;
      let q = (a0 - x).abs().max((a0 - y).abs()).max((a0 - z).abs()) / tolRf;
      var x0 = x;
      var y0 = y;
      var z0 = z;
      var mul = 1.0;
      while (q >= mul * an.abs()) {
        let lam = x0.sqrt() * y0.sqrt() + y0.sqrt() * z0.sqrt() + z0.sqrt() * x0.sqrt();
        an = (an + lam) / 4.0;
        x0 = (x0 + lam) / 4.0;
        y0 = (y0 + lam) / 4.0;
        z0 = (z0 + lam) / 4.0;
        mul *= 4.0;
      }
      let xx = (a0 - x) / (mul * an);
      let yy = (a0 - y) / (mul * an);
      let zz = -(xx + yy);
      let e2 = xx * yy - zz * zz;
      let e3 = xx * yy * zz;
      (e3 * (6930.0 * e3 + e2 * (15015.0 * e2 - 16380.0) + 17160.0) +
        e2 * ((10010.0 - 5775.0 * e2) * e2 - 24024.0) + 240240.0) / (240240.0 * an.sqrt())
    }

    export let carlsonRd(x: Float64, y: Float64, z: Float64): Float64 {
      if (isNan(x) || isNan(y) || isNan(z)) { return NaN; }
      let a0 = (x + y + 3.0 * z) / 5.0;
      var an = a0;
      let q = (a0 - x).abs().max((a0 - y).abs()).max((a0 - z).abs()) / tolRd;
      var x0 = x;
      var y0 = y;
      var z0 = z;
      var mul = 1.0;
      var s = 0.0;
      while (q >= mul * an.abs()) {
        let lam = x0.sqrt() * y0.sqrt() + y0.sqrt() * z0.sqrt() + z0.sqrt() * x0.sqrt();
        s += 1.0 / (mul * z0.sqrt() * (z0 + lam));
        an = (an + lam) / 4.0;
        x0 = (x0 + lam) / 4.0;
        y0 = (y0 + lam) / 4.0;
        z0 = (z0 + lam) / 4.0;
        mul *= 4.0;
      }
      let xx = (a0 - x) / (mul * an);
      let yy = (a0 - y) / (mul * an);
      let zz = -(xx + yy) / 3.0;
      let e2 = xx * yy - 6.0 * zz * zz;
      let e3 = (3.0 * xx * yy - 8.0 * zz * zz) * zz;
      let e4 = 3.0 * (xx * yy - zz * zz) * zz * zz;
      let e5 = xx * yy * zz * zz * zz;
      ((471240.0 - 540540.0 * e2) * e5 + (612612.0 * e2 - 540540.0 * e3 - 556920.0) * e4 +
        e3 * (306306.0 * e3 + e2 * (675675.0 * e2 - 706860.0) + 680680.0) +
        e2 * ((417690.0 - 255255.0 * e2) * e2 - 875160.0) + 4084080.0) /
        (4084080.0 * mul * an * an.sqrt()) + 3.0 * s
    }

## Sums

`u + v` as the rounded sum `s` and its rounding error `c`, exactly:
`u + v = s + c` (Knuth's two-sum).

    export let twoSum(u: Float64, v: Float64): SinCos {
      let s = u + v;
      var up = s - v;
      var vpp = s - up;
      up -= u;
      vpp -= v;
      let t = if (isZero(s)) { s } else { 0.0 - (up + vpp) };
      new SinCos(s, t)
    }

`p[o] x^n + p[o+1] x^(n-1) + ... + p[o+n]` by Horner's rule, or 0 when
`n < 0`.

    export let polyval(n: Int, p: Listed<Float64>, o: Int, x: Float64): Float64 {
      if (n < 0) { return 0.0; }
      var y = p[o];
      for (var i = 1; i <= n; i += 1) {
        y = y * x + p[o + i];
      }
      y
    }

The remainder of `x` by `y`, in [-|y|/2, |y|/2], exactly: Temper's
`%` is exact (as C's `fmod`), and so is the one step into range.
Unlike IEEE's `remainder`, a tie keeps the sign of `x`.

    export let remainder(x: Float64, y: Float64): Float64 {
      if (!isFinite(x)) { return NaN; }
      let r = x % y;
      let h = y.abs() / 2.0;
      if (r > h) { r - y.abs() } else if (r < -h) { r + y.abs() } else { r }
    }

## Angles in degrees

The remainder of `x` by 360, in [-180, 180], exact, as IEEE's
`remainder` is: ±180 is kept as given, other halfway cases give -180,
and a zero keeps the sign of `x`. Below 10¹³ degrees the quotient times
360 is exact; above, 360 times powers of two come off instead, each
subtraction exact (Sterbenz), as `fmod` does.

    export let remainder360(x: Float64): Float64 {
      if (!isFinite(x)) { return NaN; }
      if (x.abs() <= 180.0) { return x; }
      var r = if (x.abs() < 1.0e13) { x - roundHalfUp(x / 360.0) * 360.0 } else { fmod360(x) };
      if (r > 180.0) { r -= 360.0; }
      if (r < -180.0) { r += 360.0; }
      if (r == 180.0) { r = -180.0; }
      if (isZero(r)) { copySign(0.0, x) } else { r }
    }

    let fmod360(x: Float64): Float64 {
      var r = x.abs();
      var d = 360.0;
      while (d * 2.0 <= r) { d *= 2.0; }
      while (d >= 360.0) {
        if (r >= d) { r -= d; }
        d /= 2.0;
      }
      copySign(r, x)
    }

An angle reduced to [-180, 180]: 180 keeps its sign, so -180 stays
-180.

    export let angNormalize(x: Float64): Float64 {
      let y = remainder360(x);
      if (y.abs() == 180.0) { copySign(180.0, x) } else { y }
    }

A latitude, or NaN outside [-90, 90].

    export let latFix(x: Float64): Float64 {
      if (x.abs() > 90.0) { NaN } else { x }
    }

`y - x`, reduced to [-180, 180] exactly, as a sum `s + c` (the
difference `s` and the error `c`).

    export let angDiff(x: Float64, y: Float64): SinCos {
      let a = twoSum(remainder360(-x), remainder360(y));
      let b = twoSum(remainder360(a.s), a.c);
      var d = b.s;
      let t = b.c;
      if (isZero(d) || d.abs() == 180.0) {
        d = copySign(d, if (isZero(t)) { y - x } else { -t });
      }
      new SinCos(d, t)
    }

Rounds tiny angles so that values below 1/2^57 of a degree become 0,
which keeps near-singular cases away (as GeographicLib does).

    export let angRound(x: Float64): Float64 {
      let z = 1.0 / 16.0;
      var y = x.abs();
      if (y < z) { y = z - (z - y); }
      copySign(y, x)
    }

    let degree = Float64.pi / 180.0;
    export let toRadians(x: Float64): Float64 { x * degree }
    export let toDegrees(x: Float64): Float64 { x / degree }

Rounds half up, the same on every backend (hosts' own `round` differ
at halves).

    let roundHalfUp(x: Float64): Float64 { (x + 0.5).floor() }

The sine and cosine of `x` degrees, reducing it to an octant first, so
multiples of 90 give exact results.

    export let sincosd(x: Float64): SinCos {
      if (!isFinite(x)) { return new SinCos(NaN, NaN); }
      var r = remainder360(x);
      let q = roundHalfUp(r / 90.0);
      r = toRadians(r - 90.0 * q);
      quadrant(r.sin(), r.cos(), q.toInt32Unsafe(), x)
    }

The sine and cosine of `x + t` degrees, for `x` in [-180, 180] and a
small correction `t`.

    export let sincosde(x: Float64, t: Float64): SinCos {
      let q = if (isFinite(x)) { roundHalfUp(x / 90.0) } else { 0.0 };
      let r = toRadians(angRound(x - 90.0 * q + t));
      quadrant(r.sin(), r.cos(), q.toInt32Unsafe(), x)
    }

    let quadrant(s: Float64, c: Float64, q: Int, x: Float64): SinCos {
      let k = ((q % 4) + 4) % 4;
      var ss = s;
      var cc = c;
      if (k == 1) {
        ss = c;
        cc = -s;
      } else if (k == 2) {
        ss = -s;
        cc = -c;
      } else if (k == 3) {
        ss = -c;
        cc = s;
      }
      cc = cc + 0.0;
      if (isZero(ss)) { ss = copySign(ss, x); }
      new SinCos(ss, cc)
    }

`atan2(y, x)` in degrees, reducing to the first octant first, so
results on the axes and diagonals are exact.

    export let atan2d(y0: Float64, x0: Float64): Float64 {
      var y = y0;
      var x = x0;
      var q = 0;
      if (y.abs() > x.abs()) {
        q = 2;
        let t = x;
        x = y;
        y = t;
      }
      if (signBit(x)) {
        q += 1;
        x = -x;
      }
      var ang = toDegrees(y.atan2(x));
      if (q == 1) {
        ang = copySign(180.0, y) - ang;
      } else if (q == 2) {
        ang = 90.0 - ang;
      } else if (q == 3) {
        ang = -90.0 + ang;
      }
      ang
    }

A unit vector in the direction of (x, y).

    export let norm2(x: Float64, y: Float64): SinCos {
      let r = hypot(x, y);
      new SinCos(x / r, y / r)
    }

## Tests

Checks of the math helpers that core doesn't have,
at their edges: zeros of either sign, huge and tiny values, and angles
that must come out exact.

    let close(a: Float64, b: Float64, tol: Float64): Boolean {
      (a - b).abs() <= tol
    }

    test("hypot") {
      assert(hypot(3.0, 4.0) == 5.0);
      assert(hypot(-3.0, 4.0) == 5.0);
      assert(hypot(0.0, 0.0) == 0.0);
      assert(hypot(0.0, -2.0) == 2.0);
      // No overflow or underflow in the squares.
      assert(close(hypot(3.0e300, 4.0e300) / 5.0e300, 1.0, 1.0e-15));
      assert(close(hypot(3.0e-300, 4.0e-300) / 5.0e-300, 1.0, 1.0e-15));
      assert(hypot(Infinity, NaN) == Infinity);
      assert(hypot(1.0, NaN) == NaN);
    }

    test("cbrt") {
      assert(cbrt(27.0) == 3.0);
      assert(cbrt(-8.0) == -2.0);
      assert(cbrt(0.0) == 0.0);
      assert(cbrt(-0.0) == -0.0);
      assert(cbrt(1000.0) == 10.0);
      assert(close(cbrt(2.0), 1.2599210498948732, 3.0e-16));
      assert(close(cbrt(1.0e-300) / 1.0e-100, 1.0, 1.0e-15));
    }

    test("atanh") {
      assert(atanh(0.0) == 0.0);
      assert(atanh(-0.0) == -0.0);
      assert(close(atanh(0.5), 0.5493061443340549, 2.0e-16));
      assert(close(atanh(-0.5), -0.5493061443340549, 2.0e-16));
      assert(close(atanh(1.0e-10), 1.0e-10, 1.0e-26));
      assert(atanh(1.0) == Infinity);
    }

    test("copySign and signs") {
      assert(copySign(2.0, -0.0) == -2.0);
      assert(copySign(-2.0, 0.0) == 2.0);
      assert(copySign(0.0, -1.0) == -0.0);
      assert(isZero(-0.0) && isZero(0.0) && !isZero(1.0e-300));
      assert(ieeeEq(0.0, -0.0) && !ieeeEq(NaN, NaN));
    }

    test("angle reduction") {
      assert(remainder360(370.0) == 10.0);
      assert(remainder360(-190.0) == 170.0);
      assert(remainder360(180.0) == 180.0);
      // IEEE's remainder rounds the quotient 1.5 to even.
      assert(remainder360(540.0) == -180.0);
      assert(angNormalize(-180.0) == -180.0);
      assert(angNormalize(180.0) == 180.0);
      assert(angNormalize(540.0) == 180.0);
      assert(angNormalize(-540.0) == -180.0);
      assert(angNormalize(360.0) == 0.0);
      assert(angNormalize(1.0e10 + 0.5) == -79.5);
      // Zeros keep the sign of x, and huge angles are reduced exactly.
      assert(signBit(remainder360(-360.0)) && !signBit(remainder360(720.0)));
      assert(remainder360(1.2345678901234567e20) == 24.0);
      assert(remainder360(-1.0e22) == 80.0);
      assert(isZero(remainder360(1.0e300)));
      assert(remainder360(9.0e15 + 180.0) == -180.0);
    }

    test("sincosd is exact at multiples of 90") {
      let s = sincosd(90.0);
      assert(s.s == 1.0 && s.c == 0.0);
      let t = sincosd(180.0);
      assert(t.s == 0.0 && t.c == -1.0);
      let u = sincosd(-90.0);
      assert(u.s == -1.0 && u.c == 0.0);
      let v = sincosd(-0.0);
      assert(v.s == -0.0 && v.c == 1.0);
      let w = sincosd(30.0);
      assert(close(w.s, 0.5, 1.0e-16));
      let x = sincosd(720.0 + 45.0);
      assert(close(x.s, x.c, 2.0e-16));
    }

    test("atan2d") {
      assert(atan2d(1.0, 0.0) == 90.0);
      assert(atan2d(0.0, -1.0) == 180.0);
      assert(atan2d(-0.0, -1.0) == -180.0);
      assert(atan2d(1.0, 1.0) == 45.0);
      assert(atan2d(-1.0, 0.0) == -90.0);
    }

    test("angDiff is exact") {
      let d = angDiff(1.0e-20, 1.0);
      // The exact difference, as a sum.
      assert(d.s == 1.0 && d.c == -1.0e-20);
      assert(angDiff(-179.0, 179.0).s == -2.0);
      let e = angDiff(170.0, -170.0);
      assert(e.s == 20.0);
    }

    test("twoSum is error free") {
      let r = twoSum(1.0, 1.0e-20);
      assert(r.s == 1.0 && r.c == 1.0e-20);
    }
