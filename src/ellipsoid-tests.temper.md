# Ellipsoid tests

    let close(a: Float64, b: Float64, tol: Float64): Boolean {
      (a - b).abs() <= tol
    }

    test("WGS84 and GRS80") {
      assert(wgs84.a == 6378137.0);
      assert(wgs84.f == 1.0 / 298.257223563);
      // b and e² as NGA's WGS84 standard gives them.
      assert(close(wgs84.b, 6356752.314245179, 1.0e-8));
      assert(close(wgs84.e2, 0.00669437999014132, 1.0e-17));
      assert(close(wgs84.meanRadius, 6371008.771415059, 1.0e-8));
      assert(grs80.a == 6378137.0);
      assert(close(grs80.b, 6356752.314140348, 1.0e-8));
      assert(grs80.f == 1.0 / 298.257222100882711243);
    }

    test("ellipsoids by axes, flattening, or radius") {
      let e = Ellipsoid.fromAxes(3396190.0, 3376200.0) orelse panic();
      assert(close(e.f, (3396190.0 - 3376200.0) / 3396190.0, 1.0e-18));
      assert(e.b == 3376200.0);
      let s = Ellipsoid.sphere(1737400.0) orelse panic();
      assert(s.f == 0.0 && s.b == 1737400.0 && s.e2 == 0.0);
      // Prolate: b > a, so f < 0 and e² < 0.
      let p = Ellipsoid.fromFlattening(6.4e6, -1.0 / 150.0) orelse panic();
      assert(p.b > p.a && p.e2 < 0.0);
      assert(close(p.n, (-1.0 / 150.0) / (2.0 + 1.0 / 150.0), 1.0e-18));
    }

    let flatError(a: Float64, f: Float64): String {
      do { Ellipsoid.fromFlattening(a, f); "ok" } catch (e) { e.message }
    }

    let axesError(a: Float64, b: Float64): String {
      do { Ellipsoid.fromAxes(a, b); "ok" } catch (e) { e.message }
    }

    test("bad ellipsoids throw") {
      assert(flatError(0.0, 0.0) == "equatorial radius must be finite and positive");
      assert(flatError(-1.0, 0.0) == "equatorial radius must be finite and positive");
      assert(flatError(1.0, 1.0) == "polar radius must be finite and positive");
      assert(flatError(1.0, NaN) == "polar radius must be finite and positive");
      assert(axesError(1.0, 0.0) == "polar radius must be finite and positive");
      assert(flatError(Infinity, 0.0) == "equatorial radius must be finite and positive");
    }

    test("bodies from the IAU's WGCCRE report") {
      assert(iauMoon.a == 1737400.0 && iauMoon.f == 0.0);
      assert(iauMars.a == 3396190.0 && iauMars.b == 3376200.0);
      assert(iauMercury.a == 2440530.0 && iauMercury.b == 2438260.0);
      assert(iauVenus.f == 0.0);
      assert(iauJupiter.a == 71492000.0 && iauJupiter.b == 66854000.0);
      assert(iauSaturn.b == 54364000.0);
      assert(iauUranus.a == 25559000.0);
      assert(iauNeptune.b == 24341000.0);
      assert(iauPluto.a == 1188300.0);
      assert(iauSun.a == 695700000.0);
      assert(close(iauEarth.a, 6378136.6, 1.0e-9));
    }
