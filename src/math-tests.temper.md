# Math tests

Checks of the [math helpers](math.temper.md) that core doesn't have,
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
