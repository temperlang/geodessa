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

## Angles in degrees

The remainder of `x` by 360, in [-180, 180] (IEEE's `remainder`, with
±180 kept as given). Exact for |x| below about 10¹³ degrees, where
the quotient times 360 is still exact; beyond that a degree is far below
an ulp anyway.

    export let remainder360(x: Float64): Float64 {
      if (!isFinite(x)) { return NaN; }
      if (x.abs() <= 180.0) { return x; }
      let q = roundHalfUp(x / 360.0);
      var r = x - q * 360.0;
      if (r > 180.0) { r -= 360.0; }
      if (r < -180.0) { r += 360.0; }
      r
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
