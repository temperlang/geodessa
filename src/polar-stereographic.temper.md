# Polar stereographic

The polar stereographic projection, as UPS uses it at the poles:
conformal, exact in closed form, with scale `k0` at the pole, following
GeographicLib's `PolarStereographic` class (Charles Karney, MIT; see
NOTICE). For the north pole, x grows toward 90° E and y toward 180°;
for the south, x toward 90° E and y toward 0°. The convergence is the
longitude for the north pole and minus it for the south.

    export class PolarStereographic {
      public ellipsoid: Ellipsoid;
      /** The scale at the pole, k0: 0.994 for UPS. */
      public scaleFactor: Float64;
      private a: Float64;
      private e2: Float64;
      private e2m: Float64;
      private es: Float64;
      private c: Float64;

      public constructor(ellipsoid: Ellipsoid, scaleFactor: Float64): Void throws GeodessaError {
        if (!(isFinite(scaleFactor) && scaleFactor > 0.0)) {
          throw new InvalidProjection("scale factor must be finite and positive");
        }
        this.ellipsoid = ellipsoid;
        this.scaleFactor = scaleFactor;
        this.a = ellipsoid.a;
        this.e2 = ellipsoid.e2;
        this.e2m = 1.0 - ellipsoid.e2;
        let es = signedEccentricity(ellipsoid);
        this.es = es;
        this.c = (1.0 - ellipsoid.f) * eatanhe(1.0, es).exp();
      }

The forward projection, for the north pole if `north`, or the south.
Points in the other hemisphere project too, ever farther out; a
latitude outside [-90, 90], or NaN, gives NaN.

      public forward(north: Boolean, point: LatLon): ProjectionResult {
        let lat = if (north) { latFix(point.lat) } else { -latFix(point.lat) };
        let tau = tand(lat);
        let secphi = hypot(1.0, tau);
        let taup = taupOf(tau, es);
        var rho = hypot(1.0, taup) + taup.abs();
        if (ge0(taup)) { rho = if (lat != 90.0) { 1.0 / rho } else { 0.0 }; }
        rho *= 2.0 * scaleFactor * a / c;
        let k = if (lat != 90.0) { rho / a * secphi * (e2m + e2 / sq(secphi)).sqrt() } else { scaleFactor };
        let l = sincosd(point.lon);
        let x = rho * l.s;
        let y = if (north) { -rho * l.c } else { rho * l.c };
        let gamma = angNormalize(if (north) { point.lon } else { -point.lon });
        new ProjectionResult(point, new MapPoint(x, y), gamma, k)
      }

The reverse projection, its longitude in [-180, 180], 0 at the pole
itself.

      public reverse(north: Boolean, map: MapPoint): ProjectionResult {
        let rho = hypot(map.x, map.y);
        let t = if (!isZero(rho)) { rho / (2.0 * scaleFactor * a / c) } else { sq(2.220446049250313e-16) };
        let taup = (1.0 / t - t) / 2.0;
        let tau = tauOf(taup, es);
        let secphi = hypot(1.0, tau);
        let k = if (!isZero(rho)) { rho / a * secphi * (e2m + e2 / sq(secphi)).sqrt() } else { scaleFactor };
        let lat0 = atan2d(tau, 1.0);
        let lat = if (north) { lat0 } else { -lat0 };
        let lon = atan2d(map.x, if (north) { -map.y } else { map.y });
        let gamma = angNormalize(if (north) { lon } else { -lon });
        new ProjectionResult(new LatLon(lat, lon), map, gamma, k)
      }
    }

The tangent of `x` degrees, huge rather than infinite at ±90°, as
GeographicLib's `tand`.

    let tand(x: Float64): Float64 {
      let sc = sincosd(x);
      let overflow = 1.0 / sq(2.220446049250313e-16);
      if (!isZero(sc.c)) { sc.s / sc.c } else if (signBit(sc.s)) { -overflow } else { overflow }
    }

## Tests

Against [reference cases](utm-cases.temper.md) from Snyder's closed
form in 50-digit arithmetic, on WGS84 with UPS's `k0`, from 60° to the
poles: positions both ways in meters on the ground, the convergence,
and the scale.

    test("polar stereographic against reference cases") {
      let ps = wgs84.polarStereographic(0.994) orelse panic();
      var forward = 0.0;
      var reverse = 0.0;
      var convergence = 0.0;
      var scale = 0.0;
      for (let v of polarCases) {
        let north = v[0] == 1.0;
        let f = ps.forward(north, new LatLon(v[1], v[2]));
        forward = forward.max(hypot(f.map.x - v[3], f.map.y - v[4]));
        convergence = convergence.max(angDiff(f.convergence, v[5]).s.abs());
        scale = scale.max((f.scale - v[6]).abs());
        let r = ps.reverse(north, new MapPoint(v[3], v[4]));
        // At a pole, the longitude is arbitrary.
        let lon = if (v[1].abs() == 90.0) { r.point.lon } else { v[2] };
        reverse = reverse.max(groundError(wgs84, r.point, v[1], lon));
        if (v[1].abs() != 90.0) {
          convergence = convergence.max(angDiff(r.convergence, v[5]).s.abs());
        }
        scale = scale.max((r.scale - v[6]).abs());
      }
      let summary = "PS (${polarCases.length.toString()}): forward ${nm(forward)} nm, reverse ${nm(reverse)} nm, convergence ${convergence.toString()}°, scale ${scale.toString()}";
      console.log(summary);
      assert(forward < 10.0e-9 && reverse < 10.0e-9 && convergence < 1.0e-11 && scale < 1.0e-14) { summary }
    }

GeographicLib's `example-PolarStereographic.cpp` (Anchorage, UPS's
scale), as its C++ (commit 0291773) gives it.

    test("polar stereographic: GeographicLib's example") {
      let ps = wgs84.polarStereographic(0.994) orelse panic();
      let f = ps.forward(true, new LatLon(61.2, -149.9));
      assert((f.map.x - -1636848.4494429103).abs() < 1.0e-8 && (f.map.y - 2823711.750048914).abs() < 1.0e-8);
      assert((f.scale - 1.0594737184633105).abs() < 1.0e-14);
      let r = ps.reverse(true, new MapPoint(-1637.0e3, 2824.0e3));
      assert((r.point.lat - 61.197243919116588).abs() < 1.0e-13 && (r.point.lon - -149.9002360221657).abs() < 1.0e-13);
      assert((r.scale - 1.0594867839699649).abs() < 1.0e-14);
    }

    test("polar stereographic: the poles, and a bad scale") {
      let ps = wgs84.polarStereographic(0.994) orelse panic();
      let n = ps.forward(true, new LatLon(90.0, 45.0));
      assert(isZero(n.map.x) && isZero(n.map.y) && n.scale == 0.994 && n.convergence == 45.0);
      let s = ps.reverse(false, new MapPoint(0.0, 0.0));
      assert(s.point.lat == -90.0 && s.scale == 0.994);
      assert(isNan(ps.forward(true, new LatLon(NaN, 0.0)).map.x));
      let bad = do { wgs84.polarStereographic(0.0); "ok" } catch (e) { e.message };
      assert(bad == "scale factor must be finite and positive");
    }
