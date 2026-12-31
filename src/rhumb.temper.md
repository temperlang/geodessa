# Rhumb lines

A rhumb line (loxodrome) crosses every meridian at the same azimuth:
the path of a constant compass heading, a straight line on a Mercator
map. It's longer than the geodesic, except along a meridian or the
equator, and spirals into the poles. The problems are GeographicLib's
`Rhumb` class's (Charles Karney, MIT; see NOTICE), solved here exactly
for any flattening, oblate or prolate, rather than by series.

Along a rhumb line at azimuth α, the isometric latitude ψ changes with
the longitude, `dλ = tan α dψ`, and the meridian distance μ with the
length, `dμ = cos α ds`. So the azimuth is `atan2(Δλ, Δψ)`, and the
length is `hypot(Δλ, Δψ) Δμ/Δψ`. The isometric latitude has a closed
form, and the meridian distance is an elliptic integral, computed with
Carlson's R_F and R_D. For nearly east-west lines, Δμ and Δψ are both
tiny and their ratio would lose its digits, so it's computed instead
as the mean of `dμ/dψ`, which is the parallel's radius, over the ψ
interval, by Gauss-Legendre quadrature, which is exact to round-off
there.

Angles are in degrees, lengths in the ellipsoid's units (meters).

## Results

From `point1`, at azimuth `azi12` (the same all the way), to
`point2`, `s12` along the line. Past a pole the line spirals in and
ends, so a direct problem that would cross one gives the latitude
reached by going on through the pole along the meridian, and NaN for
`point2`'s longitude, as GeographicLib does. Longitudes are reduced
to [-180, 180], as for geodesics.

    export @data class RhumbResult(
      public point1: LatLon,
      public azi12: Float64,
      public point2: LatLon,
      public s12: Float64,
    ) {}

## Gauss-Legendre quadrature

Ten-point nodes and weights on [-1, 1] (Abramowitz and Stegun, table
25.4), for the mean of the parallel's radius over an interval of ψ up
to half a radian, where the error is far below round-off.

    let glNodes: List<Float64> = [
      -0.9739065285171717, -0.8650633666889845, -0.6794095682990244, -0.4333953941292472, -0.1488743389816312,
      0.1488743389816312, 0.4333953941292472, 0.6794095682990244, 0.8650633666889845, 0.9739065285171717,
    ];
    let glWeights: List<Float64> = [
      0.0666713443086881, 0.1494513491505806, 0.2190863625159820, 0.2692667193099963, 0.2955242247147529,
      0.2955242247147529, 0.2692667193099963, 0.2190863625159820, 0.1494513491505806, 0.0666713443086881,
    ];

    let quadratureLimit = 0.5;
    let panelWidth = 0.1;

## The rhumb class

    export class Rhumb {
      public ellipsoid: Ellipsoid;
      private a: Float64;
      private e2: Float64;
      private e: Float64;
      /** The quarter meridian, from the equator to a pole. */
      public quarterMeridian: Float64;

      public constructor(ellipsoid: Ellipsoid) {
        this.ellipsoid = ellipsoid;
        this.a = ellipsoid.a;
        let e2 = ellipsoid.e2;
        this.e2 = e2;
        this.e = e2.abs().sqrt();
        this.quarterMeridian = ellipsoid.a * (carlsonRf(0.0, 1.0 - e2, 1.0) - e2 / 3.0 * carlsonRd(0.0, 1.0 - e2, 1.0));
      }

### Latitudes

The meridian distance from the equator to the latitude with sine `s`
and cosine `c`: `a (E(φ, e) - e² s c / sqrt(1 - e² s²))`, with the
incomplete elliptic integral E from Carlson's.

      private meridianDistanceSc(s: Float64, c: Float64): Float64 {
        let d2 = 1.0 - e2 * s * s;
        let ee = s * carlsonRf(c * c, d2, 1.0) - e2 / 3.0 * s * s * s * carlsonRd(c * c, d2, 1.0);
        a * (ee - e2 * s * c / d2.sqrt())
      }

      /** The meridian distance from the equator to a latitude, signed. */
      public meridianDistance(lat: Float64): Float64 {
        let sc = sincosd(lat);
        meridianDistanceSc(sc.s, sc.c)
      }

The latitude a meridian distance reaches, by Newton's method from the
rectifying latitude's guess: few steps, since the meridian radius is
the exact derivative.

      public latitudeAt(mu: Float64): Float64 {
        let half = Float64.pi / 2.0;
        var phi = mu / quarterMeridian * half;
        for (var i = 0; i < 10; i += 1) {
          let s = phi.sin();
          let d2 = 1.0 - e2 * s * s;
          let m = a * (1.0 - e2) / (d2 * d2.sqrt());
          let dphi = (meridianDistanceSc(s, phi.cos()) - mu) / m;
          phi = (phi - dphi).max(-half).min(half);
          if (!(dphi.abs() > 1.0e-15)) { break; }
        }
        toDegrees(phi)
      }

`e atanh(e x)`, as an imaginary `e` makes it for a prolate ellipsoid.

      private eatanhe(x: Float64): Float64 {
        if (ge0(e2)) { e * atanh(e * x) } else { -e * (e * x).atan() }
      }

The tangent of the conformal latitude, from the tangent of the
geodetic one, and back by Newton's method (GeographicLib's `taupf` and
`tauf`).

      private taupf(tau: Float64): Float64 {
        if (!isFinite(tau)) { return tau; }
        let tau1 = hypot(1.0, tau);
        let sig = eatanhe(tau / tau1).sinh();
        hypot(1.0, sig) * tau - sig * tau1
      }

      private tauf(taup: Float64): Float64 {
        let e2m = 1.0 - e2;
        let tol = epsilon.sqrt() / 10.0;
        var tau = if (taup.abs() > 70.0) { taup * eatanhe(1.0).exp() } else { taup / e2m };
        let stol = tol * taup.abs().max(1.0);
        if (!(tau.abs() < 2.0 / epsilon.sqrt())) { return tau; }
        for (var i = 0; i < 5; i += 1) {
          let taupa = taupf(tau);
          let dtau = (taup - taupa) * (1.0 + e2m * sq(tau)) / (e2m * hypot(1.0, tau) * hypot(1.0, taupa));
          tau += dtau;
          if (!(dtau.abs() >= stol)) { break; }
        }
        tau
      }

      /** The isometric latitude, in radians: infinite at the poles. */
      public isometricLatitude(lat: Float64): Float64 {
        let sc = sincosd(lat);
        asinh(taupf(sc.s / sc.c))
      }

The latitude at an isometric latitude, in radians, and the poles at
the infinities: the inverse of `isometricLatitude`.

      public latitudeFromIsometric(psi: Float64): Float64 {
        atan2d(tauf(psi.sinh()), 1.0)
      }

The parallel's radius where the conformal latitude's tangent is `taup`,
for the quadrature below.

      public radiusAt(taup: Float64): Float64 {
        a / (1.0 + (1.0 - e2) * sq(tauf(taup))).sqrt()
      }

### The inverse problem

The rhumb line from `point1` to `point2`, the short way around in
longitude: its azimuth and length. Bad latitudes, or NaN, give NaN.

      public inverse(point1: LatLon, point2: LatLon): RhumbResult {
        let lat1 = point1.lat;
        let lon1 = point1.lon;
        let lat2 = point2.lat;
        let lon2 = point2.lon;
        if (isNan(latFix(lat1)) || isNan(latFix(lat2)) || !isFinite(lon1) || !isFinite(lon2)) {
          return new RhumbResult(new LatLon(latFix(lat1), lon1), NaN, new LatLon(latFix(lat2), lon2), NaN);
        }
        let lon12 = angDiff(lon1, lon2).s;
        let psi1 = isometricLatitude(lat1);
        let psi2 = isometricLatitude(lat2);
        let dpsi = if (lat1 == lat2) { 0.0 } else { psi2 - psi1 };
        let azi12 = atan2d(lon12, toDegrees(dpsi));
        let dlam = toRadians(lon12);
        let mu1 = meridianDistance(lat1);
        let mu2 = meridianDistance(lat2);
        let s12 = if (!isFinite(dpsi) || dpsi.abs() >= quadratureLimit) {
          (mu2 - mu1).abs() * hypot(1.0, dlam / dpsi)
        } else {
          hypot(dlam, dpsi) * meanRadius(this, psi1, psi1 + dpsi, mu1, mu2)
        };
        new RhumbResult(reduced(point1), azi12, reduced(point2), s12)
      }

### The direct problem

Where a rhumb line from `point1` at azimuth `azi12` is after distance
`s12` (negative goes backward).

      public direct(point1: LatLon, azi12: Float64, s12: Float64): RhumbResult {
        line(point1, azi12).position(s12)
      }

      public line(point1: LatLon, azi12: Float64): RhumbLine {
        new RhumbLine(this, point1, azi12)
      }

`count` points evenly spaced along the rhumb line between two points,
both ends included.

      public waypoints(point1: LatLon, point2: LatLon, count: Int): List<LatLon> {
        let points = new ListBuilder<LatLon>();
        if (count <= 0) { return points.toList(); }
        points.add(reduced(point1));
        if (count == 1) { return points.toList(); }
        let r = inverse(point1, point2);
        let l = line(point1, r.azi12);
        let steps = (count - 1).toFloat64();
        for (var i = 1; i < count - 1; i += 1) {
          points.add(l.position(r.s12 * i.toFloat64() / steps).point2);
        }
        points.add(reduced(point2));
        points.toList()
      }
    }

The mean of `dμ/dψ`, the parallel's radius, over [psi1, psi2]: Δμ/Δψ,
or for a short interval, by quadrature.

    let meanRadius(rhumb: Rhumb, psi1: Float64, psi2: Float64, mu1: Float64, mu2: Float64): Float64 {
      let dpsi = psi2 - psi1;
      if (!isFinite(dpsi) || dpsi.abs() >= quadratureLimit) {
        return (mu2 - mu1) / dpsi;
      }
      // Panels of at most a tenth of a radian, for very flattened
      // ellipsoids, whose singularities come nearer.
      let panels = (dpsi.abs() / panelWidth).ceil().max(1.0);
      let h = dpsi / (2.0 * panels);
      var sum = 0.0;
      let n = panels.toInt32Unsafe();
      for (var j = 0; j < n; j += 1) {
        let m = psi1 + h * (2.0 * j.toFloat64() + 1.0);
        for (var k = 0; k < 10; k += 1) {
          sum += glWeights[k] * rhumb.radiusAt((m + h * glNodes[k]).sinh());
        }
      }
      sum / (2.0 * panels)
    }

## Lines

A rhumb line from a point at an azimuth, set up once for many points
along it.

    export class RhumbLine {
      public rhumb: Rhumb;
      /** The start, as given, but NaN for a latitude outside [-90, 90]. */
      public point1: LatLon;
      public azi12: Float64;
      // point1, with its longitude reduced, for results.
      private start: LatLon;
      private salp: Float64;
      private calp: Float64;
      private mu1: Float64;
      private psi1: Float64;
      private r1: Float64;

      public constructor(rhumb: Rhumb, point1: LatLon, azi12: Float64) {
        this.rhumb = rhumb;
        let lat1 = point1.lat;
        let p1 = if (latFix(lat1) == lat1) { point1 } else { new LatLon(latFix(lat1), point1.lon) };
        this.point1 = p1;
        this.start = reduced(p1);
        this.azi12 = angNormalize(azi12);
        let sc = sincosd(azi12);
        this.salp = sc.s;
        this.calp = sc.c;
        this.mu1 = rhumb.meridianDistance(lat1);
        this.psi1 = rhumb.isometricLatitude(lat1);
        let e = rhumb.ellipsoid;
        let p = sincosd(lat1);
        this.r1 = e.a * p.c / (1.0 - e.e2 * sq(p.s)).sqrt();
      }

      /** The point at distance `s12` along the line. */
      public position(s12: Float64): RhumbResult { genPosition(s12, false) }

The same, with `point2`'s longitude unrolled: `point1`'s plus how far
east the line went, so a line once around a parallel ends 360° on.

      public unrolledPosition(s12: Float64): RhumbResult { genPosition(s12, true) }

      private genPosition(s12: Float64, unroll: Boolean): RhumbResult {
        let q = rhumb.quarterMeridian;
        let mu2 = mu1 + s12 * calp;
        var lat2 = NaN;
        var lon2 = NaN;
        if (mu2.abs() <= q) {
          var dlam = 0.0;
          if (isZero(calp)) {
            lat2 = point1.lat;
            dlam = salp * s12 / r1;
          } else {
            lat2 = rhumb.latitudeAt(mu2);
            let psi2 = rhumb.isometricLatitude(lat2);
            let dpsi = psi2 - psi1;
            dlam = if (isZero(salp)) {
              0.0
            } else if (!isFinite(dpsi) || dpsi.abs() >= quadratureLimit) {
              salp * dpsi / calp
            } else {
              salp * s12 / meanRadius(rhumb, psi1, psi2, mu1, mu2)
            };
          }
          let lon12 = toDegrees(dlam);
          let lon1 = point1.lon;
          lon2 = if (unroll) { lon1 + lon12 } else { angNormalize(angNormalize(lon1) + angNormalize(lon12)) };
        } else {
          // Through the pole and on, in rectifying degrees.
          var m = angNormalize(mu2 / q * 90.0);
          if (m.abs() > 90.0) { m = angNormalize(180.0 - m); }
          lat2 = rhumb.latitudeAt(m / 90.0 * q);
        }
        new RhumbResult(start, azi12, new LatLon(lat2, lon2), s12)
      }
    }

## Tests

Against [reference rhumb lines](rhumb-cases.temper.md) computed by
numerical integration, on WGS84, Saturn (f ≈ 1/10), an ellipsoid with
f = 1/2, and prolate ones with f = -1/50 and f = -1 (twice as tall as
wide): the inverse problem's azimuth and length, and the direct
problem's end point, in meters on the ground, scaled to an Earth-sized
body (by WGS84's a over the larger semi-axis).

    let near(a: Float64, b: Float64, tol: Float64): Boolean {
      (a - b).abs() <= tol
    }

Largest errors, in meters scaled to the Earth's size: of the inverse
length and azimuth (the azimuth's times the length), and of the direct
end point.

    class RhumbErrors(public var length: Float64, public var azimuth: Float64, public var position: Float64) {}

    let measureRhumb(k: RhumbCases): RhumbErrors {
      let rhumb = k.ellipsoid.rhumb();
      let scale = 6378137.0 / k.ellipsoid.a.max(k.ellipsoid.b);
      let e = new RhumbErrors(0.0, 0.0, 0.0);
      for (let c of k.lines) {
        let r = rhumb.inverse(new LatLon(c[0], c[1]), new LatLon(c[2], c[3]));
        e.length = e.length.max((r.s12 - c[5]).abs() * scale);
        e.azimuth = e.azimuth.max(angDiff(r.azi12, c[4]).s.abs() * Float64.pi / 180.0 * c[5] * scale);
        // From a pole, the longitude is arbitrary.
        if (c[0].abs() == 90.0) { continue; }
        let d = rhumb.direct(new LatLon(c[0], c[1]), c[4], c[5]);
        // On the ground: degrees times the meridian's and the parallel's
        // radii there. At a pole, the longitude is arbitrary.
        let el = k.ellipsoid;
        let p = sincosd(c[2]);
        let w2 = 1.0 - el.e2 * sq(p.s);
        let dlat = toRadians((d.point2.lat - c[2]).abs()) * el.a * (1.0 - el.e2) / (w2 * w2.sqrt());
        let dlon = if (c[2].abs() == 90.0) { 0.0 } else { toRadians(angDiff(d.point2.lon, c[3]).s.abs()) * el.a * p.c / w2.sqrt() };
        e.position = e.position.max(hypot(dlat, dlon) * scale);
      }
      e
    }

Errors are logged in nanometers, by `nm` from the
[conformance tests](geodtest.temper.md).

    test("reference rhumb lines") {
      for (let k of rhumbCases) {
        let e = measureRhumb(k);
        let summary = "rhumb ${k.name}: s12 ${nm(e.length)} nm, azi12 ${nm(e.azimuth)} nm, direct ${nm(e.position)} nm";
        console.log(summary);
        assert(e.length < 20.0e-9 && e.azimuth < 20.0e-9 && e.position < 20.0e-9) { summary }
      }
    }

    test("past a pole, the latitude reflects and the longitude is NaN") {
      for (let k of rhumbCases) {
        let rhumb = k.ellipsoid.rhumb();
        for (let c of k.poles) {
          let d = rhumb.direct(new LatLon(c[0], 0.0), c[1], c[2]);
          assert(near(d.point2.lat, c[3], 1.0e-12)) { "${k.name}: ${d.point2.lat.toString()} != ${c[3].toString()}" }
          assert(isNan(d.point2.lon));
        }
      }
    }

    let rh = wgs84.rhumb();

    test("special lines") {
      // Along the equator, the length is the arc.
      var r = rh.inverse(new LatLon(0.0, 0.0), new LatLon(0.0, 90.0));
      assert(r.azi12 == 90.0 && near(r.s12, 6378137.0 * Float64.pi / 2.0, 1.0e-8));
      // Along a meridian, the meridian distance: pole to pole.
      r = rh.inverse(new LatLon(-90.0, 0.0), new LatLon(90.0, 0.0));
      assert(r.azi12 == 0.0 && near(r.s12, 2.0 * 10001965.729312725, 1.0e-8));
      r = rh.inverse(new LatLon(10.0, 20.0), new LatLon(-10.0, 20.0));
      assert(r.azi12 == 180.0);
      // Westward across the antimeridian, the short way.
      r = rh.inverse(new LatLon(30.0, 179.0), new LatLon(30.0, -179.0));
      assert(r.azi12 == 90.0 && near(r.s12, rh.inverse(new LatLon(30.0, 0.0), new LatLon(30.0, 2.0)).s12, 1.0e-8));
      // Bad latitudes give NaN.
      assert(isNan(rh.inverse(new LatLon(91.0, 0.0), new LatLon(0.0, 0.0)).s12));
      assert(isNan(rh.direct(new LatLon(NaN, 0.0), 30.0, 1000.0).point2.lat));
      // Due east keeps the latitude exactly.
      let d = rh.direct(new LatLon(45.0, 10.0), 90.0, 1.0e6);
      assert(d.point2.lat == 45.0 && d.azi12 == 90.0);
      // On a sphere, a rhumb line due northeast from the equator to 45°:
      // length 45° of arc times sqrt 2, longitude change the isometric
      // latitude, ln(tan(67.5°)).
      let sphere = (Ellipsoid.sphere(1000.0) orelse panic()).rhumb();
      let s = sphere.direct(new LatLon(0.0, 0.0), 45.0, 1000.0 * Float64.pi / 4.0 * 2.0.sqrt());
      assert(near(s.point2.lat, 45.0, 1.0e-12));
      assert(near(s.point2.lon, toDegrees((67.5 * Float64.pi / 180.0).tan().log()), 1.0e-12));
    }

    test("lines: many points along one rhumb line") {
      let line = rh.line(new LatLon(40.6, -73.8), 81.17394966091634);
      let end = line.position(6095917.162537507);
      assert(near(end.point2.lat, 49.01666667, 1.0e-11) && near(end.point2.lon, 2.55, 1.0e-11));
      let half = line.position(6095917.162537507 / 2.0);
      let a = rh.inverse(new LatLon(40.6, -73.8), half.point2);
      assert(near(a.s12, 6095917.162537507 / 2.0, 1.0e-8));
      assert(near(a.azi12, 81.17394966091634, 1.0e-12));
      // Unrolled, a line around a parallel ends 360° on.
      let around = rh.line(new LatLon(0.0, 10.0), 90.0).unrolledPosition(2.0 * Float64.pi * 6378137.0);
      assert(near(around.point2.lon, 370.0, 1.0e-9));
      let pts = rh.waypoints(new LatLon(40.6, -73.8), new LatLon(49.01666667, 2.55), 3);
      assert(pts.length == 3 && near(pts[1].lat, half.point2.lat, 1.0e-12) && near(pts[1].lon, half.point2.lon, 1.0e-12));
    }
