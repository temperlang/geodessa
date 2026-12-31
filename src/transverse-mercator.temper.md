# Transverse Mercator

The transverse Mercator projection, as UTM uses it: conformal, true to
scale (times `k0`) along a central meridian, by Krüger's series in the
third flattening `n` as Charles Karney extended them to sixth order
(*Transverse Mercator with an accuracy of a few nanometers*, J. Geodesy
85, 2011), following GeographicLib's `TransverseMercator` class (MIT;
see NOTICE). Within 3,900 km of the central meridian the error is
about 5 nm on the Earth. It grows as `n⁷`: about 6 nm for a flattening
of 1/100, but 0.7 µm for 1/50. Farther out, accuracy falls off
([Karney's test data](tmcoords.temper.md) measures how, out to 90°),
and the projection is singular on the equator 90° from the central
meridian. There, and for map coordinates far off the map, results are
infinities or NaN, as GeographicLib's are, except in Python for now:
Temper's Python translation passes `sinh`, `cosh`, and `exp` straight
to Python's `math`, which raises `OverflowError` instead (a Temper
bug, not worked around here).

Points 90° or more from the central meridian go to the back of the
projection: northings past the quarter meridian, as GeographicLib
gives them.

## Results

A projected point: the geographic `point` and its place on the map,
`map`, x east and y north in meters; the meridian convergence, the
angle in degrees from true north clockwise to grid north (positive
east of the central meridian in the northern hemisphere); and the
scale, the map's length over the ground's at the point.

    export @data class ProjectionResult(
      public point: LatLon,
      public map: MapPoint,
      public convergence: Float64,
      public scale: Float64,
    ) {}

A projection that can't be: a scale that isn't finite and positive.

    export class InvalidProjection(public message: String) extends GeodessaError {
      public toString(): String { message }
    }

## Conformal latitude

The tangent of the conformal latitude from the tangent of the geodetic
one, and back by Newton's method, as GeographicLib's `taupf` and
`tauf` give them, with `es` the eccentricity, negative for a prolate
ellipsoid, where it's imaginary.

    let eatanhe(x: Float64, es: Float64): Float64 {
      if (es > 0.0) { es * atanh(es * x) } else { -es * (es * x).atan() }
    }

    let taupOf(tau: Float64, es: Float64): Float64 {
      if (!isFinite(tau)) { return tau; }
      let tau1 = hypot(1.0, tau);
      let sig = eatanhe(tau / tau1, es).sinh();
      hypot(1.0, sig) * tau - sig * tau1
    }

    let tauOf(taup: Float64, es: Float64): Float64 {
      let eps = 2.220446049250313e-16;
      let e2m = 1.0 - es * es.abs();
      let tol = eps.sqrt() / 10.0;
      var tau = if (taup.abs() > 70.0) { taup * eatanhe(1.0, es).exp() } else { taup / e2m };
      let stol = tol * taup.abs().max(1.0);
      if (!(tau.abs() < 2.0 / eps.sqrt())) { return tau; }
      for (var i = 0; i < 5; i += 1) {
        let taupa = taupOf(tau, es);
        let dtau = (taup - taupa) * (1.0 + e2m * sq(tau)) / (e2m * hypot(1.0, tau) * hypot(1.0, taupa));
        tau += dtau;
        if (!(dtau.abs() >= stol)) { break; }
      }
      tau
    }

The signed eccentricity of an ellipsoid, as above.

    let signedEccentricity(e: Ellipsoid): Float64 {
      copySign(e.e2.abs().sqrt(), e.f)
    }

## The series

Krüger's coefficients α (forward) and β (reverse), and the rectifying
radius over `a`, to sixth order in `n`.

    let krugerAlpha(n: Float64): List<Float64> {
      [
        0.0,
        n * (1.0 / 2.0 + n * (-2.0 / 3.0 + n * (5.0 / 16.0 + n * (41.0 / 180.0 + n * (-127.0 / 288.0 + n * 7891.0 / 37800.0))))),
        n * n * (13.0 / 48.0 + n * (-3.0 / 5.0 + n * (557.0 / 1440.0 + n * (281.0 / 630.0 + n * -1983433.0 / 1935360.0)))),
        n * n * n * (61.0 / 240.0 + n * (-103.0 / 140.0 + n * (15061.0 / 26880.0 + n * 167603.0 / 181440.0))),
        n * n * n * n * (49561.0 / 161280.0 + n * (-179.0 / 168.0 + n * 6601661.0 / 7257600.0)),
        n * n * n * n * n * (34729.0 / 80640.0 + n * -3418889.0 / 1995840.0),
        n * n * n * n * n * n * 212378941.0 / 319334400.0,
      ]
    }

    let krugerBeta(n: Float64): List<Float64> {
      [
        0.0,
        n * (1.0 / 2.0 + n * (-2.0 / 3.0 + n * (37.0 / 96.0 + n * (-1.0 / 360.0 + n * (-81.0 / 512.0 + n * 96199.0 / 604800.0))))),
        n * n * (1.0 / 48.0 + n * (1.0 / 15.0 + n * (-437.0 / 1440.0 + n * (46.0 / 105.0 + n * -1118711.0 / 3870720.0)))),
        n * n * n * (17.0 / 480.0 + n * (-37.0 / 840.0 + n * (-209.0 / 4480.0 + n * 5569.0 / 90720.0))),
        n * n * n * n * (4397.0 / 161280.0 + n * (-11.0 / 504.0 + n * -830251.0 / 7257600.0)),
        n * n * n * n * n * (4583.0 / 161280.0 + n * -108847.0 / 3991680.0),
        n * n * n * n * n * n * 20648693.0 / 638668800.0,
      ]
    }

A sum `ζ + Σ c[j] sin(2jζ)` and its derivative `1 + Σ 2j c[j]
cos(2jζ)`, for complex `ζ = xi + i eta`, by Clenshaw's method, with
`sign` 1 for the forward series and -1 for the reverse. The four
results are the sum's real and imaginary parts, then the
derivative's.

    let clenshaw(c: List<Float64>, sign: Float64, xi: Float64, eta: Float64): List<Float64> {
      let c0 = (2.0 * xi).cos();
      let ch0 = (2.0 * eta).cosh();
      let s0 = (2.0 * xi).sin();
      let sh0 = (2.0 * eta).sinh();
      // a = 2 cos(2 zeta).
      let ar = 2.0 * c0 * ch0;
      let ai = -2.0 * s0 * sh0;
      var y0r = 0.0;
      var y0i = 0.0;
      var y1r = 0.0;
      var y1i = 0.0;
      var z0r = 0.0;
      var z0i = 0.0;
      var z1r = 0.0;
      var z1i = 0.0;
      var j = c.length - 1;
      while (j > 0) {
        let cj = sign * c[j];
        let jj = 2.0 * j.toFloat64() * cj;
        let ny1r = ar * y0r - ai * y0i - y1r + cj;
        let ny1i = ar * y0i + ai * y0r - y1i;
        let nz1r = ar * z0r - ai * z0i - z1r + jj;
        let nz1i = ar * z0i + ai * z0r - z1i;
        y1r = ny1r;
        y1i = ny1i;
        z1r = nz1r;
        z1i = nz1i;
        j -= 1;
        let ck = sign * c[j];
        let kk = 2.0 * j.toFloat64() * ck;
        let ny0r = ar * y1r - ai * y1i - y0r + ck;
        let ny0i = ar * y1i + ai * y1r - y0i;
        let nz0r = ar * z1r - ai * z1i - z0r + kk;
        let nz0i = ar * z1i + ai * z1r - z0i;
        y0r = ny0r;
        y0i = ny0i;
        z0r = nz0r;
        z0i = nz0i;
        j -= 1;
      }
      // The derivative: 1 - z1 + cos(2 zeta) z0.
      let hr = ar / 2.0;
      let hi = ai / 2.0;
      let dr = 1.0 - z1r + hr * z0r - hi * z0i;
      let di = -z1i + hr * z0i + hi * z0r;
      // The sum: zeta + sin(2 zeta) y0.
      let sr = s0 * ch0;
      let si = c0 * sh0;
      [xi + sr * y0r - si * y0i, eta + sr * y0i + si * y0r, dr, di]
    }

## The projection

    export class TransverseMercator {
      public ellipsoid: Ellipsoid;
      /** The scale on the central meridian, k0: 0.9996 for UTM. */
      public scaleFactor: Float64;
      private a1: Float64;
      private b1: Float64;
      private c: Float64;
      private e2: Float64;
      private e2m: Float64;
      private es: Float64;
      private alp: List<Float64>;
      private bet: List<Float64>;

      public constructor(ellipsoid: Ellipsoid, scaleFactor: Float64): Void throws GeodessaError {
        if (!(isFinite(scaleFactor) && scaleFactor > 0.0)) {
          throw new InvalidProjection("scale factor must be finite and positive");
        }
        this.ellipsoid = ellipsoid;
        this.scaleFactor = scaleFactor;
        let n = ellipsoid.n;
        let n2 = n * n;
        let b1 = (n2 * (n2 * (n2 + 4.0) + 64.0) + 256.0) / 256.0 / (1.0 + n);
        this.b1 = b1;
        this.a1 = b1 * ellipsoid.a;
        this.e2 = ellipsoid.e2;
        this.e2m = 1.0 - ellipsoid.e2;
        let es = signedEccentricity(ellipsoid);
        this.es = es;
        this.c = (1.0 - ellipsoid.e2).sqrt() * eatanhe(1.0, es).exp();
        this.alp = krugerAlpha(n);
        this.bet = krugerBeta(n);
      }

The forward projection: a point to the map, for the central meridian
`centralMeridian`, with x from the central meridian and y from the
equator. A latitude outside [-90, 90], or NaN, gives NaN.

      public forward(centralMeridian: Float64, point: LatLon): ProjectionResult {
        var lat = latFix(point.lat);
        var lon = angDiff(centralMeridian, point.lon).s;
        // The projection is symmetric in both; work in the first quadrant.
        var latsign = if (signBit(lat)) { -1.0 } else { 1.0 };
        let lonsign = if (signBit(lon)) { -1.0 } else { 1.0 };
        lon *= lonsign;
        lat *= latsign;
        let backside = lon > 90.0;
        if (backside) {
          if (isZero(lat)) { latsign = -1.0; }
          lon = 180.0 - lon;
        }
        let p = sincosd(lat);
        let l = sincosd(lon);
        // Gauss-Schreiber coordinates (xip, etap), on the sphere of the
        // conformal latitude, with their convergence and scale.
        var xip = Float64.pi / 2.0;
        var etap = 0.0;
        var gamma = lon;
        var k = c;
        if (lat != 90.0) {
          let tau = p.s / p.c;
          let taup = taupOf(tau, es);
          xip = taup.atan2(l.c);
          etap = asinh(l.s / hypot(taup, l.c));
          gamma = atan2d(l.s * taup, l.c * hypot(1.0, taup));
          k = (e2m + e2 * sq(p.c)).sqrt() * hypot(1.0, tau) / hypot(taup, l.c);
        }
        // Then Krüger's series to the ellipsoid's transverse Mercator.
        let z = clenshaw(alp, 1.0, xip, etap);
        gamma -= atan2d(z[3], z[2]);
        k *= b1 * hypot(z[2], z[3]);
        let xi = z[0];
        let eta = z[1];
        let y = a1 * scaleFactor * (if (backside) { Float64.pi - xi } else { xi }) * latsign;
        let x = a1 * scaleFactor * eta * lonsign;
        if (backside) { gamma = 180.0 - gamma; }
        gamma = angNormalize(gamma * latsign * lonsign);
        new ProjectionResult(point, new MapPoint(x, y), gamma, k * scaleFactor)
      }

The reverse projection: a place on the map, x from the central
meridian and y from the equator, to the point there, its longitude
reduced to [-180, 180].

      public reverse(centralMeridian: Float64, map: MapPoint): ProjectionResult {
        var xi = map.y / (a1 * scaleFactor);
        var eta = map.x / (a1 * scaleFactor);
        let xisign = if (signBit(xi)) { -1.0 } else { 1.0 };
        let etasign = if (signBit(eta)) { -1.0 } else { 1.0 };
        xi *= xisign;
        eta *= etasign;
        let backside = xi > Float64.pi / 2.0;
        if (backside) { xi = Float64.pi - xi; }
        let z = clenshaw(bet, -1.0, xi, eta);
        var gamma = atan2d(z[3], z[2]);
        var k = b1 / hypot(z[2], z[3]);
        let xip = z[0];
        let etap = z[1];
        let s = etap.sinh();
        // cos(pi/2) may come out a hair negative.
        let c1 = xip.cos().max(0.0);
        let r = hypot(s, c1);
        var lat = 90.0;
        var lon = 0.0;
        if (!isZero(r)) {
          lon = atan2d(s, c1);
          let sxip = xip.sin();
          let tau = tauOf(sxip / r, es);
          gamma += atan2d(sxip * etap.tanh(), c1);
          lat = atan2d(tau, 1.0);
          k *= (e2m + e2 / (1.0 + sq(tau))).sqrt() * hypot(1.0, tau) * r;
        } else {
          k *= c;
        }
        lat *= xisign;
        if (backside) { lon = 180.0 - lon; }
        lon = angNormalize(lon * etasign + centralMeridian);
        if (backside) { gamma = 180.0 - gamma; }
        gamma = angNormalize(gamma * xisign * etasign);
        new ProjectionResult(new LatLon(lat, lon), map, gamma, k * scaleFactor)
      }
    }

## Tests

Against [reference cases](utm-cases.temper.md) computed from first
principles in 50-digit arithmetic: on WGS84 with UTM's `k0` within UTM
zones and forced zones (to 510 km from the central meridian), farther
out to 3,900 km, and on an ellipsoid with f = 1/100. Errors are in
meters on the ground for positions, both ways, and the convergence's
and scale's errors as they are, logged by group.

    class TmErrors(
      public var forward: Float64,
      public var reverse: Float64,
      public var convergence: Float64,
      public var scale: Float64,
    ) {}

    let groundError(e: Ellipsoid, got: LatLon, lat: Float64, lon: Float64): Float64 {
      let p = sincosd(lat);
      let w2 = 1.0 - e.e2 * sq(p.s);
      let dlat = toRadians((got.lat - lat).abs()) * e.a * (1.0 - e.e2) / (w2 * w2.sqrt());
      let dlon = toRadians(angDiff(got.lon, lon).s.abs()) * e.a * p.c / w2.sqrt();
      hypot(dlat, dlon)
    }

    class TmCases(
      public name: String,
      public ellipsoid: Ellipsoid,
      public k0: Float64,
      public points: List<List<Float64>>,
    ) {}

    let tmGroups(): List<TmCases> {
      [
        new TmCases("utm", wgs84, 0.9996, tmUtmCases),
        new TmCases("far", wgs84, 0.9996, tmFarCases),
        new TmCases("f = 1/100", Ellipsoid.fromFlattening(6400000.0, 0.01) orelse panic(), 1.0, tmFlatCases),
      ]
    }

    let measureTm(g: TmCases): TmErrors {
      let tm = new TransverseMercator(g.ellipsoid, g.k0) orelse panic();
      let e = new TmErrors(0.0, 0.0, 0.0, 0.0);
      for (let v of g.points) {
        let f = tm.forward(0.0, new LatLon(v[0], v[1]));
        e.forward = e.forward.max(hypot(f.map.x - v[2], f.map.y - v[3]));
        e.convergence = e.convergence.max(angDiff(f.convergence, v[4]).s.abs());
        e.scale = e.scale.max((f.scale - v[5]).abs());
        let r = tm.reverse(0.0, new MapPoint(v[2], v[3]));
        e.reverse = e.reverse.max(groundError(g.ellipsoid, r.point, v[0], v[1]));
        e.convergence = e.convergence.max(angDiff(r.convergence, v[4]).s.abs());
        e.scale = e.scale.max((r.scale - v[5]).abs());
      }
      e
    }

The limits leave room for hosts' `sin`, `cos`, and `atan2`, which
differ by an ulp or so: 10 nm for positions, 10⁻¹¹ degrees for the
convergence, and 10⁻¹⁴ for the scale.

    test("transverse Mercator against reference cases") {
      for (let g of tmGroups()) {
        let e = measureTm(g);
        let summary = "TM ${g.name} (${g.points.length.toString()}): forward ${nm(e.forward)} nm, reverse ${nm(e.reverse)} nm, convergence ${e.convergence.toString()}°, scale ${e.scale.toString()}";
        console.log(summary);
        assert(e.forward < 10.0e-9 && e.reverse < 10.0e-9 && e.convergence < 1.0e-11 && e.scale < 1.0e-14) { summary }
      }
    }

    let tmClose(a: Float64, b: Float64, tol: Float64): Boolean { (a - b).abs() <= tol }

    test("transverse Mercator: the pole, the back, symmetry, NaN") {
      let tm = wgs84.transverseMercator(0.9996) orelse panic();
      // The pole: y is the quarter meridian times k0, whatever the
      // longitude.
      let pole = tm.forward(0.0, new LatLon(90.0, 30.0));
      assert(tmClose(pole.map.x, 0.0, 1.0e-9) && tmClose(pole.map.y, 0.9996 * 10001965.729312725, 1.0e-6));
      assert(tmClose(pole.convergence, 30.0, 1.0e-12));
      let back = tm.reverse(0.0, pole.map);
      assert(tmClose(back.point.lat, 90.0, 1.0e-9));
      // Signs mirror, in both coordinates and the convergence.
      let a = tm.forward(3.0, new LatLon(40.0, 5.0));
      let b = tm.forward(3.0, new LatLon(-40.0, 1.0));
      assert(a.map.x == -b.map.x && a.map.y == -b.map.y && a.convergence == b.convergence);
      // The back of the projection: 120° from the central meridian is
      // past the quarter meridian, and comes back.
      let far = tm.forward(0.0, new LatLon(30.0, 120.0));
      assert(far.map.y > 0.9996 * 10001965.729312725);
      let farBack = tm.reverse(0.0, far.map);
      assert(tmClose(farBack.point.lat, 30.0, 1.0e-9) && tmClose(farBack.point.lon, 120.0, 1.0e-9));
      // The central meridian, any longitude convention.
      let cm = tm.forward(-177.0, new LatLon(10.0, 183.0));
      assert(isZero(cm.map.x) && isZero(cm.convergence) && tmClose(cm.scale, 0.9996, 1.0e-15));
      assert(isNan(tm.forward(0.0, new LatLon(91.0, 0.0)).map.y));
      assert(isNan(tm.forward(0.0, new LatLon(NaN, 0.0)).map.x));
    }

GeographicLib's own cases: its `TransverseMercatorProj` regression
tests (`tests/CMakeLists.txt`: the pole on a sphere's scale, f = 1/150,
and a prolate ellipsoid), to the digits they print, and its
`example-TransverseMercator.cpp` (Madrid, on the International
ellipsoid), as GeographicLib's C++ (commit 0291773) gives it.

    test("transverse Mercator: GeographicLib's cases") {
      let tm1 = wgs84.transverseMercator(1.0) orelse panic();
      // The pole, k0 = 1: y is the quarter meridian.
      let pole = tm1.forward(0.0, new LatLon(90.0, 75.0));
      assert(tmClose(pole.map.x, 0.0, 1.0e-9) && tmClose(pole.map.y, 10001965.7293127228, 1.0e-6));
      assert(tmClose(pole.convergence, 75.0, 1.0e-12) && tmClose(pole.scale, 1.0, 1.0e-15));
      let poleBack = tm1.reverse(0.0, new MapPoint(0.0, 10001965.7293127228));
      assert(poleBack.point.lat > 89.99999999999 && tmClose(poleBack.scale, 1.0, 1.0e-12));
      // a = 6,400 km, f = 1/150, both ways.
      let e150 = Ellipsoid.fromFlattening(6400000.0, 1.0 / 150.0) orelse panic();
      let tm150 = new TransverseMercator(e150, 0.9996) orelse panic();
      let f = tm150.forward(0.0, new LatLon(20.0, 30.0));
      assert(tmClose(f.map.x, 3266035.453860, 5.0e-7) && tmClose(f.map.y, 2518371.552676, 5.0e-7));
      assert(tmClose(f.convergence, 11.207356502141, 5.0e-13) && tmClose(f.scale, 1.134138960741, 5.0e-13));
      let r = tm150.reverse(0.0, new MapPoint(3.3e6, 2.5e6));
      assert(tmClose(r.point.lat, 19.80370996793, 5.0e-12) && tmClose(r.point.lon, 30.24919702282, 5.0e-12));
      assert(tmClose(r.convergence, 11.214378172893, 5.0e-13) && tmClose(r.scale, 1.137025775759, 5.0e-13));
      // Prolate, f = -1/25.
      let prolate = Ellipsoid.fromFlattening(6400000.0, -1.0 / 25.0) orelse panic();
      let p = (new TransverseMercator(prolate, 0.9996) orelse panic()).reverse(0.0, new MapPoint(0.0, 300.0e3));
      assert(tmClose(p.point.lat, 2.48430, 5.0e-6) && tmClose(p.point.lon, 0.0, 5.0e-6));
      assert(tmClose(p.convergence, 0.0, 5.0e-7) && tmClose(p.scale, 0.999600, 5.0e-7));
      // Madrid, UTM zone 30 on the International ellipsoid.
      let intl = Ellipsoid.fromFlattening(6378388.0, 1.0 / 297.0) orelse panic();
      let tmIntl = new TransverseMercator(intl, 0.9996) orelse panic();
      let madrid = tmIntl.forward(-3.0, new LatLon(40.4, -3.7));
      assert(tmClose(madrid.map.x, -59404.612780794945, 1.0e-8) && tmClose(madrid.map.y, 4472467.2099104291, 1.0e-8));
      let back = tmIntl.reverse(-3.0, new MapPoint(441.0e3 - 500.0e3, 4472.0e3));
      assert(tmClose(back.point.lat, 40.395820016680695, 1.0e-13) && tmClose(back.point.lon, -3.6951892490354274, 1.0e-13));
    }

    let tmError(k0: Float64): String {
      do { new TransverseMercator(wgs84, k0); "ok" } catch (e) { e.message }
    }

    test("a bad scale factor throws") {
      assert(tmError(0.0) == "scale factor must be finite and positive");
      assert(tmError(-1.0) == "scale factor must be finite and positive");
      assert(tmError(NaN) == "scale factor must be finite and positive");
      assert(tmError(Infinity) == "scale factor must be finite and positive");
      assert(tmError(1.0) == "ok");
    }
