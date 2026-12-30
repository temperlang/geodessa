# Geodesics

The shortest path between two points on an ellipsoid, by Charles
Karney's method (*Algorithms for geodesics*, Journal of Geodesy 87,
2013), ported from his GeographicLib (MIT; see NOTICE). It solves the
inverse problem (the distance and azimuths between two points) and the
direct problem (where a start, an azimuth, and a distance lead), with
the reduced length, the geodesic scales, and the area between the
geodesic and the equator. Unlike Vincenty's method, the inverse
problem always converges, nearly antipodal points included.

The series are of sixth order in the flattening, as GeographicLib's
default: accurate to round-off, about 15 nm on the Earth, for |f| up to
about 1/100, which covers the Earth, the Moon, Mars, and Mercury, and
oblate and prolate alike. Errors grow for larger |f|, as on Jupiter
and Saturn (see the README for measured errors); an exact method with
elliptic integrals is in the plan.

Angles are in degrees, azimuths clockwise from north, lengths in the
ellipsoid's units (meters).

## Results

Everything about one geodesic, from `point1` to `point2`, each with
its azimuth there: `s12` is the distance, `a12` the arc length on the
auxiliary sphere in degrees, `m12` the reduced length, `scale12` and `scale21` the geodesic scales
M12 and M21, and `area12` the area between the geodesic and the
equator, S12, in square meters, positive counterclockwise. Longitudes
are reduced to [-180, 180]; a point given that way comes back as the
same object.

    export @data class GeodesicResult(
      public point1: LatLon,
      public azi1: Float64,
      public point2: LatLon,
      public azi2: Float64,
      public s12: Float64,
      public a12: Float64,
      public m12: Float64,
      public scale12: Float64,
      public scale21: Float64,
      public area12: Float64,
    ) {}

The outputs to compute, to save time when only some are needed, as
GeographicLib's output mask: the distance `s12`, the azimuths, the
reduced length `m12`, the geodesic scales, and the area. Built by
name, as in `{ class: GeodesicOutputs, distance: true }`, and given to
`Geodesic.withOutputs`; the rest come back NaN. The points and the arc
length always come back, and so do the direct problem's distance and
azimuths, which cost nothing. Every output is the default.

    export @data class GeodesicOutputs(
      public distance: Boolean = false,
      public azimuths: Boolean = false,
      public reducedLength: Boolean = false,
      public scales: Boolean = false,
      public area: Boolean = false,
    ) {}

    export let allGeodesicOutputs = new GeodesicOutputs(true, true, true, true, true);

    let distanceOnly = { class: GeodesicOutputs, distance: true };

## Constants

    let order = 6;
    let maxit1 = 20;
    // 20 + 53 bits of mantissa + 10.
    let maxit2 = 83;
    let epsilon = 2.220446049250313e-16;
    // sqrt of the smallest normal double, 2^-511.
    let tiny = 1.4916681462400413e-154;
    let tol0 = epsilon;
    let tol1 = 200.0 * epsilon;
    let tol2 = 1.4901161193847656e-8;
    let tolb = epsilon;
    let xthresh = 1000.0 * tol2;

The series' coefficients, as GeographicLib generates them with Maxima:
for each term, the numerators of a polynomial, then its denominator.

    let a1Coeff: List<Float64> = [
      1.0,
      4.0,
      64.0,
      0.0,
      256.0,
    ];
    let c1Coeff: List<Float64> = [
      -1.0, 6.0, -16.0, 32.0,
      -9.0, 64.0, -128.0, 2048.0,
      9.0, -16.0, 768.0,
      3.0, -5.0, 512.0,
      -7.0, 1280.0,
      -7.0, 2048.0,
    ];
    let c1pCoeff: List<Float64> = [
      205.0, -432.0, 768.0, 1536.0,
      4005.0, -4736.0, 3840.0, 12288.0,
      -225.0, 116.0, 384.0,
      -7173.0, 2695.0, 7680.0,
      3467.0, 7680.0,
      38081.0, 61440.0,
    ];
    let a2Coeff: List<Float64> = [
      -11.0,
      -28.0,
      -192.0,
      0.0,
      256.0,
    ];
    let c2Coeff: List<Float64> = [
      1.0, 2.0, 16.0, 32.0,
      35.0, 64.0, 384.0, 2048.0,
      15.0, 80.0, 768.0,
      7.0, 35.0, 512.0,
      63.0, 1280.0,
      77.0, 2048.0,
    ];
    let a3Coeff: List<Float64> = [
      -3.0, 128.0,
      -2.0, -3.0, 64.0,
      -1.0, -3.0, -1.0, 16.0,
      3.0, -1.0, -2.0, 8.0,
      1.0, -1.0, 2.0,
      1.0, 1.0,
    ];
    let c3Coeff: List<Float64> = [
      3.0, 128.0,
      2.0, 5.0, 128.0,
      -1.0, 3.0, 3.0, 64.0,
      -1.0, 0.0, 1.0, 8.0,
      -1.0, 1.0, 4.0,
      5.0, 256.0,
      1.0, 3.0, 128.0,
      -3.0, -2.0, 3.0, 64.0,
      1.0, -3.0, 2.0, 32.0,
      7.0, 512.0,
      -10.0, 9.0, 384.0,
      5.0, -9.0, 5.0, 192.0,
      7.0, 512.0,
      -14.0, 7.0, 512.0,
      21.0, 2560.0,
    ];
    let c4Coeff: List<Float64> = [
      97.0, 15015.0,
      1088.0, 156.0, 45045.0,
      -224.0, -4784.0, 1573.0, 45045.0,
      -10656.0, 14144.0, -4576.0, -858.0, 45045.0,
      64.0, 624.0, -4576.0, 6864.0, -3003.0, 15015.0,
      100.0, 208.0, 572.0, 3432.0, -12012.0, 30030.0, 45045.0,
      1.0, 9009.0,
      -2944.0, 468.0, 135135.0,
      5792.0, 1040.0, -1287.0, 135135.0,
      5952.0, -11648.0, 9152.0, -2574.0, 135135.0,
      -64.0, -624.0, 4576.0, -6864.0, 3003.0, 135135.0,
      8.0, 10725.0,
      1856.0, -936.0, 225225.0,
      -8448.0, 4992.0, -1144.0, 225225.0,
      -1440.0, 4160.0, -4576.0, 1716.0, 225225.0,
      -136.0, 63063.0,
      1024.0, -208.0, 105105.0,
      3584.0, -3328.0, 1144.0, 315315.0,
      -128.0, 135135.0,
      -2560.0, 832.0, 405405.0,
      128.0, 99099.0,
    ];

## Series

`A1 - 1`, `C1`, `C1'`, `A2 - 1`, and `C2` from Karney's paper, as
functions of `eps`. The `c` lists have room for indexes 1 through 6.

    let a1m1f(eps: Float64): Float64 {
      let t = polyval(3, a1Coeff, 0, sq(eps)) / a1Coeff[4];
      (t + eps) / (1.0 - eps)
    }

    let a2m1f(eps: Float64): Float64 {
      let t = polyval(3, a2Coeff, 0, sq(eps)) / a2Coeff[4];
      (t - eps) / (1.0 + eps)
    }

    let cSeries(coeff: List<Float64>, eps: Float64, c: ListBuilder<Float64>): Void {
      let eps2 = sq(eps);
      var d = eps;
      var o = 0;
      for (var l = 1; l <= order; l += 1) {
        let m = (order - l) >> 1;
        c.set(l, d * polyval(m, coeff, o, eps2) / coeff[o + m + 1]);
        o += m + 2;
        d *= eps;
      }
    }

    let newSeries(n: Int): ListBuilder<Float64> {
      let c = new ListBuilder<Float64>();
      for (var i = 0; i < n; i += 1) { c.add(0.0); }
      c
    }

`sum c[k] sin(2kx)` (with `sinp`) or `sum c[k] cos((2k+1)x)`, by
Clenshaw summation.

    let sinCosSeries(sinp: Boolean, sinx: Float64, cosx: Float64, c: Listed<Float64>): Float64 {
      var k = c.length;
      var n = k - (if (sinp) { 1 } else { 0 });
      let ar = 2.0 * (cosx - sinx) * (cosx + sinx);
      var y1 = 0.0;
      var y0 = 0.0;
      if ((n & 1) != 0) {
        k -= 1;
        y0 = c[k];
      }
      n = n >> 1;
      while (n > 0) {
        n -= 1;
        k -= 1;
        y1 = ar * y0 - y1 + c[k];
        k -= 1;
        y0 = ar * y1 - y0 + c[k];
      }
      if (sinp) { 2.0 * sinx * cosx * y0 } else { cosx * (y0 - y1) }
    }

The root of Karney's astroid equation, for starting nearly antipodal
inverse problems.

    let astroid(x: Float64, y: Float64): Float64 {
      let p = sq(x);
      let q = sq(y);
      let r = (p + q - 1.0) / 6.0;
      if (isZero(q) && !(r > 0.0)) { return 0.0; }
      let s = p * q / 4.0;
      let r2 = sq(r);
      let r3 = r * r2;
      let disc = s * (s + 2.0 * r3);
      var u = r;
      if (ge0(disc)) {
        var t3 = s + r3;
        t3 += if (lt0(t3)) { -disc.sqrt() } else { disc.sqrt() };
        let t = cbrt(t3);
        u += t + (if (isZero(t)) { 0.0 } else { r2 / t });
      } else {
        let ang = (-disc).sqrt().atan2(-(s + r3));
        u += 2.0 * r * (ang / 3.0).cos();
      }
      let v = (sq(u) + q).sqrt();
      let uv = if (lt0(u)) { q / (v - u) } else { u + v };
      let w = (uv - q) / (2.0 * v);
      uv / ((uv + sq(w)).sqrt() + w)
    }

## Internal results

    class Lengths(
      public s12b: Float64,
      public m12b: Float64,
      public m0: Float64,
      public mm12: Float64,
      public mm21: Float64,
    ) {}

    class Start(
      public sig12: Float64,
      public salp1: Float64,
      public calp1: Float64,
      public salp2: Float64,
      public calp2: Float64,
      public dnm: Float64,
    ) {}

    class Lambda(
      public lam12: Float64,
      public salp2: Float64,
      public calp2: Float64,
      public sig12: Float64,
      public ssig1: Float64,
      public csig1: Float64,
      public ssig2: Float64,
      public csig2: Float64,
      public eps: Float64,
      public domg12: Float64,
      public dlam12: Float64,
    ) {}

    class Inverse(
      public a12: Float64,
      public s12: Float64,
      public salp1: Float64,
      public calp1: Float64,
      public salp2: Float64,
      public calp2: Float64,
      public m12: Float64,
      public mm12: Float64,
      public mm21: Float64,
      public ss12: Float64,
    ) {}

## The geodesic class

    export class Geodesic {
      public ellipsoid: Ellipsoid;
      /** What `inverse`, `direct`, and lines compute. */
      public outputs: GeodesicOutputs;
      private a: Float64;
      private f: Float64;
      private f1: Float64;
      private e2: Float64;
      private ep2: Float64;
      private n: Float64;
      private b: Float64;
      private c2: Float64;
      private etol2: Float64;
      private a3x: List<Float64>;
      private c3x: List<Float64>;
      private c4x: List<Float64>;

      public constructor(ellipsoid: Ellipsoid, outputs: GeodesicOutputs = allGeodesicOutputs) {
        let a = ellipsoid.a;
        let f = ellipsoid.f;
        let e2 = ellipsoid.e2;
        let n = ellipsoid.n;
        let b = ellipsoid.b;
        this.ellipsoid = ellipsoid;
        this.outputs = outputs;
        this.a = a;
        this.f = f;
        this.f1 = 1.0 - f;
        this.e2 = e2;
        this.ep2 = ellipsoid.ep2;
        this.n = n;
        this.b = b;
        // The authalic radius squared, times 2, for areas.
        let ratio = if (isZero(e2)) {
          1.0
        } else if (e2 > 0.0) {
          atanh(e2.sqrt()) / e2.abs().sqrt()
        } else {
          (-e2).sqrt().atan() / e2.abs().sqrt()
        };
        this.c2 = (sq(a) + sq(b) * ratio) / 2.0;
        this.etol2 = 0.1 * tol2 / ((f.abs().max(0.001) * (1.0 - f / 2.0).min(1.0) / 2.0).sqrt());
        // A3's coefficients, as polynomials in n.
        let a3 = new ListBuilder<Float64>();
        var o = 0;
        for (var j = order - 1; j >= 0; j -= 1) {
          let m = (order - j - 1).min(j);
          a3.add(polyval(m, a3Coeff, o, n) / a3Coeff[o + m + 1]);
          o += m + 2;
        }
        this.a3x = a3.toList();
        let c3 = new ListBuilder<Float64>();
        o = 0;
        for (var l = 1; l < order; l += 1) {
          for (var j = order - 1; j >= l; j -= 1) {
            let m = (order - j - 1).min(j);
            c3.add(polyval(m, c3Coeff, o, n) / c3Coeff[o + m + 1]);
            o += m + 2;
          }
        }
        this.c3x = c3.toList();
        let c4 = new ListBuilder<Float64>();
        o = 0;
        for (var l = 0; l < order; l += 1) {
          for (var j = order - 1; j >= l; j -= 1) {
            let m = order - j - 1;
            c4.add(polyval(m, c4Coeff, o, n) / c4Coeff[o + m + 1]);
            o += m + 2;
          }
        }
        this.c4x = c4.toList();
      }

### Series that depend on the ellipsoid

      public a3f(eps: Float64): Float64 { polyval(order - 1, a3x, 0, eps) }

      public c3f(eps: Float64, c: ListBuilder<Float64>): Void {
        var mult = 1.0;
        var o = 0;
        for (var l = 1; l < order; l += 1) {
          let m = order - l - 1;
          mult *= eps;
          c.set(l, mult * polyval(m, c3x, o, eps));
          o += m + 1;
        }
      }

      public c4f(eps: Float64, c: ListBuilder<Float64>): Void {
        var mult = 1.0;
        var o = 0;
        for (var l = 0; l < order; l += 1) {
          let m = order - l - 1;
          c.set(l, mult * polyval(m, c4x, o, eps));
          o += m + 1;
          mult *= eps;
        }
      }

The distance, and, with `full`, the reduced length and geodesic
scales, on the unit auxiliary sphere; without, those are NaN.

      private lengths(
        eps: Float64, sig12: Float64,
        ssig1: Float64, csig1: Float64, dn1: Float64,
        ssig2: Float64, csig2: Float64, dn2: Float64,
        cbet1: Float64, cbet2: Float64, full: Boolean,
        c1a: ListBuilder<Float64>, c2a: ListBuilder<Float64>,
      ): Lengths {
        var a1 = a1m1f(eps);
        cSeries(c1Coeff, eps, c1a);
        let b1 = sinCosSeries(true, ssig2, csig2, c1a) - sinCosSeries(true, ssig1, csig1, c1a);
        let s12b = (1.0 + a1) * (sig12 + b1);
        if (!full) { return new Lengths(s12b, NaN, NaN, NaN, NaN); }
        var a2 = a2m1f(eps);
        cSeries(c2Coeff, eps, c2a);
        let m0x = a1 - a2;
        a2 = 1.0 + a2;
        a1 = 1.0 + a1;
        let b2 = sinCosSeries(true, ssig2, csig2, c2a) - sinCosSeries(true, ssig1, csig1, c2a);
        let j12 = m0x * sig12 + (a1 * b1 - a2 * b2);
        let m12b = dn2 * (csig1 * ssig2) - dn1 * (ssig1 * csig2) - csig1 * csig2 * j12;
        let csig12 = csig1 * csig2 + ssig1 * ssig2;
        let t = ep2 * (cbet1 - cbet2) * (cbet1 + cbet2) / (dn1 + dn2);
        let mm12 = csig12 + (t * ssig2 - csig2 * j12) * ssig1 / dn1;
        let mm21 = csig12 - (t * ssig1 - csig1 * j12) * ssig2 / dn2;
        new Lengths(s12b, m12b, m0x, mm12, mm21)
      }

A starting azimuth for Newton's method, or the whole answer for short
lines (when `sig12 >= 0`).

      private inverseStart(
        sbet1: Float64, cbet1: Float64, dn1: Float64,
        sbet2: Float64, cbet2: Float64, dn2: Float64,
        lam12: Float64, slam12: Float64, clam12: Float64,
        c1a: ListBuilder<Float64>, c2a: ListBuilder<Float64>,
      ): Start {
        var sig12 = -1.0;
        var salp2 = NaN;
        var calp2 = NaN;
        var dnm = NaN;
        let sbet12 = sbet2 * cbet1 - cbet2 * sbet1;
        let cbet12 = cbet2 * cbet1 + sbet2 * sbet1;
        var sbet12a = sbet2 * cbet1;
        sbet12a += cbet2 * sbet1;
        let shortline = ge0(cbet12) && sbet12 < 0.5 && cbet2 * lam12 < 0.5;
        var somg12 = slam12;
        var comg12 = clam12;
        if (shortline) {
          var sbetm2 = sq(sbet1 + sbet2);
          sbetm2 /= sbetm2 + sq(cbet1 + cbet2);
          dnm = (1.0 + ep2 * sbetm2).sqrt();
          let omg12 = lam12 / (f1 * dnm);
          somg12 = omg12.sin();
          comg12 = omg12.cos();
        }
        var salp1 = cbet2 * somg12;
        var calp1 = if (ge0(comg12)) {
          sbet12 + cbet2 * sbet1 * sq(somg12) / (1.0 + comg12)
        } else {
          sbet12a - cbet2 * sbet1 * sq(somg12) / (1.0 - comg12)
        };
        let ssig12 = hypot(salp1, calp1);
        let csig12 = sbet1 * sbet2 + cbet1 * cbet2 * comg12;
        if (shortline && ssig12 < etol2) {
          salp2 = cbet1 * somg12;
          calp2 = sbet12 - cbet1 * sbet2 * (if (ge0(comg12)) { sq(somg12) / (1.0 + comg12) } else { 1.0 - comg12 });
          let u = norm2(salp2, calp2);
          salp2 = u.s;
          calp2 = u.c;
          sig12 = ssig12.atan2(csig12);
        } else if (n.abs() >= 0.1 || ge0(csig12) || ssig12 >= 6.0 * n.abs() * Float64.pi * sq(cbet1)) {
          // Nothing: the first guess is good enough.
        } else {
          let lam12x = (-slam12).atan2(-clam12);
          var x = 0.0;
          var y = 0.0;
          var lamscale = 0.0;
          var betscale = 0.0;
          if (ge0(f)) {
            let k2 = sq(sbet1) * ep2;
            let eps = k2 / (2.0 * (1.0 + (1.0 + k2).sqrt()) + k2);
            lamscale = f * cbet1 * a3f(eps) * Float64.pi;
            betscale = lamscale * cbet1;
            x = lam12x / lamscale;
            y = sbet12a / betscale;
          } else {
            let cbet12a = cbet2 * cbet1 - sbet2 * sbet1;
            let bet12a = sbet12a.atan2(cbet12a);
            let l = lengths(n, Float64.pi + bet12a, sbet1, -cbet1, dn1, sbet2, cbet2, dn2, cbet1, cbet2, true, c1a, c2a);
            x = -1.0 + l.m12b / (cbet1 * cbet2 * l.m0 * Float64.pi);
            betscale = if (x < -0.01) { sbet12a / x } else { -f * sq(cbet1) * Float64.pi };
            lamscale = betscale / cbet1;
            y = lam12x / lamscale;
          }
          if (y > -tol1 && x > -1.0 - xthresh) {
            if (ge0(f)) {
              salp1 = (1.0).min(-x);
              calp1 = -(1.0 - sq(salp1)).sqrt();
            } else {
              calp1 = (if (x > -tol1) { 0.0 } else { -1.0 }).max(x);
              salp1 = (1.0 - sq(calp1)).sqrt();
            }
          } else {
            let k = astroid(x, y);
            let omg12a = lamscale * (if (ge0(f)) { -x * k / (1.0 + k) } else { -y * (1.0 + k) / k });
            somg12 = omg12a.sin();
            comg12 = -omg12a.cos();
            salp1 = cbet2 * somg12;
            calp1 = sbet12a - cbet2 * sbet1 * sq(somg12) / (1.0 - comg12);
          }
        }
        if (salp1 > 0.0 && !isNan(salp1)) {
          let u = norm2(salp1, calp1);
          salp1 = u.s;
          calp1 = u.c;
        } else {
          salp1 = 1.0;
          calp1 = 0.0;
        }
        new Start(sig12, salp1, calp1, salp2, calp2, dnm)
      }

The longitude difference for a given starting azimuth, and its
derivative, for Newton's method.

      private lambda12(
        sbet1: Float64, cbet1: Float64, dn1: Float64,
        sbet2: Float64, cbet2: Float64, dn2: Float64,
        salp1: Float64, calp10: Float64,
        slam120: Float64, clam120: Float64, diffp: Boolean,
        c1a: ListBuilder<Float64>, c2a: ListBuilder<Float64>, c3a: ListBuilder<Float64>,
      ): Lambda {
        var calp1 = calp10;
        if (isZero(sbet1) && isZero(calp1)) { calp1 = -tiny; }
        let salp0 = salp1 * cbet1;
        let calp0 = hypot(calp1, salp1 * sbet1);
        let somg1 = salp0 * sbet1;
        let comg1 = calp1 * cbet1;
        let u1 = norm2(sbet1, calp1 * cbet1);
        let ssig1 = u1.s;
        let csig1 = u1.c;
        let salp2 = if (!ieeeEq(cbet2, cbet1)) { salp0 / cbet2 } else { salp1 };
        let calp2 = if (!ieeeEq(cbet2, cbet1) || !ieeeEq(sbet2.abs(), -sbet1)) {
          (sq(calp1 * cbet1) + (if (cbet1 < -sbet1) { (cbet2 - cbet1) * (cbet1 + cbet2) } else { (sbet1 - sbet2) * (sbet1 + sbet2) })).sqrt() / cbet2
        } else {
          calp1.abs()
        };
        let somg2 = salp0 * sbet2;
        let comg2 = calp2 * cbet2;
        let u2 = norm2(sbet2, calp2 * cbet2);
        let ssig2 = u2.s;
        let csig2 = u2.c;
        let sig12 = ((csig1 * ssig2 - ssig1 * csig2).max(0.0) + 0.0).atan2(csig1 * csig2 + ssig1 * ssig2);
        let somg12 = (comg1 * somg2 - somg1 * comg2).max(0.0) + 0.0;
        let comg12 = comg1 * comg2 + somg1 * somg2;
        let eta = (somg12 * clam120 - comg12 * slam120).atan2(comg12 * clam120 + somg12 * slam120);
        let k2 = sq(calp0) * ep2;
        let eps = k2 / (2.0 * (1.0 + (1.0 + k2).sqrt()) + k2);
        c3f(eps, c3a);
        let b312 = sinCosSeries(true, ssig2, csig2, c3a) - sinCosSeries(true, ssig1, csig1, c3a);
        let domg12 = -f * a3f(eps) * salp0 * (sig12 + b312);
        let lam12 = eta + domg12;
        var dlam12 = NaN;
        if (diffp) {
          if (isZero(calp2)) {
            dlam12 = -2.0 * f1 * dn1 / sbet1;
          } else {
            let l = lengths(eps, sig12, ssig1, csig1, dn1, ssig2, csig2, dn2, cbet1, cbet2, true, c1a, c2a);
            dlam12 = l.m12b * f1 / (calp2 * cbet2);
          }
        }
        new Lambda(lam12, salp2, calp2, sig12, ssig1, csig1, ssig2, csig2, eps, domg12, dlam12)
      }

### The inverse problem

      private genInverse(lat1In: Float64, lon1: Float64, lat2In: Float64, lon2: Float64, outputs: GeodesicOutputs): Inverse {
        // The reduced length and scales, which share their series.
        let full = outputs.reducedLength || outputs.scales;
        var a12 = NaN;
        var s12 = NaN;
        var m12 = NaN;
        var mm12 = NaN;
        var mm21 = NaN;
        var ss12 = NaN;
        let ad = angDiff(lon1, lon2);
        var lon12 = ad.s;
        var lon12s = ad.c;
        var lonsign = if (signBit(lon12)) { -1.0 } else { 1.0 };
        lon12 = lonsign * lon12;
        lon12s = lonsign * lon12s;
        let lam12 = toRadians(lon12);
        let sl = sincosde(lon12, lon12s);
        let slam12 = sl.s;
        let clam12 = sl.c;
        lon12s = (180.0 - lon12) - lon12s;
        var lat1 = angRound(latFix(lat1In));
        var lat2 = angRound(latFix(lat2In));
        let swapp = if (lat1.abs() < lat2.abs()) { -1.0 } else { 1.0 };
        if (swapp < 0.0) {
          lonsign *= -1.0;
          let t = lat1;
          lat1 = lat2;
          lat2 = t;
        }
        let latsign = if (signBit(-lat1)) { -1.0 } else { 1.0 };
        lat1 *= latsign;
        lat2 *= latsign;
        let p1 = sincosd(lat1);
        let q1 = norm2(p1.s * f1, p1.c);
        let sbet1 = q1.s;
        let cbet1 = q1.c.max(tiny);
        let p2 = sincosd(lat2);
        let q2 = norm2(p2.s * f1, p2.c);
        var sbet2 = q2.s;
        var cbet2 = q2.c.max(tiny);
        if (cbet1 < -sbet1) {
          if (ieeeEq(cbet2, cbet1)) { sbet2 = copySign(sbet1, sbet2); }
        } else {
          if (ieeeEq(sbet2.abs(), -sbet1)) { cbet2 = cbet1; }
        }
        let dn1 = (1.0 + ep2 * sq(sbet1)).sqrt();
        let dn2 = (1.0 + ep2 * sq(sbet2)).sqrt();
        let c1a = newSeries(order + 1);
        let c2a = newSeries(order + 1);
        let c3a = newSeries(order);
        var salp1 = 0.0;
        var calp1 = 0.0;
        var salp2 = 0.0;
        var calp2 = 0.0;
        var s12x = 0.0;
        var m12x = 0.0;
        var sig12 = 0.0;
        var meridian = lat1 == -90.0 || isZero(slam12);
        if (meridian) {
          calp1 = clam12;
          salp1 = slam12;
          calp2 = 1.0;
          salp2 = 0.0;
          let ssig1 = sbet1;
          let csig1 = calp1 * cbet1;
          let ssig2 = sbet2;
          let csig2 = calp2 * cbet2;
          sig12 = ((csig1 * ssig2 - ssig1 * csig2).max(0.0) + 0.0).atan2(csig1 * csig2 + ssig1 * ssig2);
          let l = lengths(n, sig12, ssig1, csig1, dn1, ssig2, csig2, dn2, cbet1, cbet2, true, c1a, c2a);
          s12x = l.s12b;
          m12x = l.m12b;
          mm12 = l.mm12;
          mm21 = l.mm21;
          if (sig12 < tol2 || ge0(m12x)) {
            if (sig12 < 3.0 * tiny || (sig12 < tol0 && (lt0(s12x) || lt0(m12x)))) {
              sig12 = 0.0;
              m12x = 0.0;
              s12x = 0.0;
            }
            m12x *= b;
            s12x *= b;
            a12 = toDegrees(sig12);
          } else {
            meridian = false;
          }
        }
        var somg12 = 2.0;
        var comg12 = 0.0;
        var omg12 = 0.0;
        var domg12 = 0.0;
        var eps = 0.0;
        if (!meridian && isZero(sbet1) && (!(f > 0.0) || lon12s >= f * 180.0)) {
          // Along the equator.
          calp1 = 0.0;
          calp2 = 0.0;
          salp1 = 1.0;
          salp2 = 1.0;
          s12x = a * lam12;
          sig12 = lam12 / f1;
          omg12 = sig12;
          m12x = b * sig12.sin();
          mm12 = sig12.cos();
          mm21 = mm12;
          a12 = lon12 / f1;
        } else if (!meridian) {
          let st = inverseStart(sbet1, cbet1, dn1, sbet2, cbet2, dn2, lam12, slam12, clam12, c1a, c2a);
          sig12 = st.sig12;
          salp1 = st.salp1;
          calp1 = st.calp1;
          salp2 = st.salp2;
          calp2 = st.calp2;
          if (ge0(sig12)) {
            // Short lines, solved by the start.
            let dnm = st.dnm;
            s12x = sig12 * b * dnm;
            m12x = sq(dnm) * b * (sig12 / dnm).sin();
            mm12 = (sig12 / dnm).cos();
            mm21 = mm12;
            a12 = toDegrees(sig12);
            omg12 = lam12 / (f1 * dnm);
          } else {
            var ssig1 = 0.0;
            var csig1 = 0.0;
            var ssig2 = 0.0;
            var csig2 = 0.0;
            var numit = 0;
            var tripn = false;
            var tripb = false;
            var salp1a = tiny;
            var calp1a = 1.0;
            var salp1b = tiny;
            var calp1b = -1.0;
            while (true) {
              let lam = lambda12(sbet1, cbet1, dn1, sbet2, cbet2, dn2, salp1, calp1, slam12, clam12, numit < maxit1, c1a, c2a, c3a);
              let v = lam.lam12;
              salp2 = lam.salp2;
              calp2 = lam.calp2;
              sig12 = lam.sig12;
              ssig1 = lam.ssig1;
              csig1 = lam.csig1;
              ssig2 = lam.ssig2;
              csig2 = lam.csig2;
              eps = lam.eps;
              domg12 = lam.domg12;
              let dv = lam.dlam12;
              if (tripb || !(v.abs() >= (if (tripn) { 8.0 } else { 1.0 }) * tol0) || numit == maxit2) {
                break;
              }
              if (v > 0.0 && (numit > maxit1 || calp1 / salp1 > calp1b / salp1b)) {
                salp1b = salp1;
                calp1b = calp1;
              } else if (lt0(v) && (numit > maxit1 || calp1 / salp1 < calp1a / salp1a)) {
                salp1a = salp1;
                calp1a = calp1;
              }
              numit += 1;
              if (numit < maxit1 && dv > 0.0 && !isNan(dv)) {
                let dalp1 = -v / dv;
                if (dalp1.abs() < Float64.pi) {
                  let sdalp1 = dalp1.sin();
                  let cdalp1 = dalp1.cos();
                  let nsalp1 = salp1 * cdalp1 + calp1 * sdalp1;
                  if (nsalp1 > 0.0 && !isNan(nsalp1)) {
                    let u = norm2(nsalp1, calp1 * cdalp1 - salp1 * sdalp1);
                    salp1 = u.s;
                    calp1 = u.c;
                    tripn = v.abs() <= 16.0 * tol0;
                    continue;
                  }
                }
              }
              // Bisection, when Newton's step goes astray.
              let u = norm2((salp1a + salp1b) / 2.0, (calp1a + calp1b) / 2.0);
              salp1 = u.s;
              calp1 = u.c;
              tripn = false;
              tripb = (salp1a - salp1).abs() + (calp1a - calp1) < tolb ||
                (salp1 - salp1b).abs() + (calp1 - calp1b) < tolb;
            }
            if (outputs.distance || full) {
              let l = lengths(eps, sig12, ssig1, csig1, dn1, ssig2, csig2, dn2, cbet1, cbet2, full, c1a, c2a);
              s12x = l.s12b * b;
              m12x = l.m12b * b;
              mm12 = l.mm12;
              mm21 = l.mm21;
            }
            a12 = toDegrees(sig12);
            let sd = domg12.sin();
            let cd = domg12.cos();
            somg12 = slam12 * cd - clam12 * sd;
            comg12 = clam12 * cd + slam12 * sd;
          }
        }
        s12 = 0.0 + s12x;
        m12 = 0.0 + m12x;
        if (outputs.area) {
          ss12 = areaUnder(salp1, calp1, sbet1, cbet1, salp2, calp2, sbet2, cbet2, meridian, somg12, comg12, omg12) *
            (swapp * lonsign * latsign) + 0.0;
        }
        if (swapp < 0.0) {
          var t = salp1;
          salp1 = salp2;
          salp2 = t;
          t = calp1;
          calp1 = calp2;
          calp2 = t;
          t = mm12;
          mm12 = mm21;
          mm21 = t;
        }
        salp1 *= swapp * lonsign;
        calp1 *= swapp * latsign;
        salp2 *= swapp * lonsign;
        calp2 *= swapp * latsign;
        new Inverse(a12, s12, salp1, calp1, salp2, calp2, m12, mm12, mm21, ss12)
      }

The area between the geodesic and the equator, before the swaps are
undone.

      private areaUnder(
        salp1: Float64, calp1: Float64, sbet1: Float64, cbet1: Float64,
        salp2: Float64, calp2: Float64, sbet2: Float64, cbet2: Float64,
        meridian: Boolean, somg12In: Float64, comg12In: Float64, omg12: Float64,
      ): Float64 {
        var ss12 = 0.0;
        let salp0 = salp1 * cbet1;
        let calp0 = hypot(calp1, salp1 * sbet1);
        if (!isZero(calp0) && !isZero(salp0)) {
          let v1 = norm2(sbet1, calp1 * cbet1);
          let v2 = norm2(sbet2, calp2 * cbet2);
          let k2 = sq(calp0) * ep2;
          let eps4 = k2 / (2.0 * (1.0 + (1.0 + k2).sqrt()) + k2);
          let a4 = sq(a) * calp0 * salp0 * e2;
          let c4a = newSeries(order);
          c4f(eps4, c4a);
          let b41 = sinCosSeries(false, v1.s, v1.c, c4a);
          let b42 = sinCosSeries(false, v2.s, v2.c, c4a);
          ss12 = a4 * (b42 - b41);
        }
        var somg12 = somg12In;
        var comg12 = comg12In;
        if (!meridian && somg12 == 2.0) {
          somg12 = omg12.sin();
          comg12 = omg12.cos();
        }
        var alp12 = 0.0;
        if (!meridian && comg12 > -0.7071 && sbet2 - sbet1 < 1.75) {
          let domg = 1.0 + comg12;
          let dbet1 = 1.0 + cbet1;
          let dbet2 = 1.0 + cbet2;
          alp12 = 2.0 * (somg12 * (sbet1 * dbet2 + sbet2 * dbet1)).atan2(domg * (sbet1 * sbet2 + dbet1 * dbet2));
        } else {
          var salp12 = salp2 * calp1 - calp2 * salp1;
          var calp12 = calp2 * calp1 + salp2 * salp1;
          if (isZero(salp12) && lt0(calp12)) {
            salp12 = tiny * calp1;
            calp12 = -1.0;
          }
          alp12 = salp12.atan2(calp12);
        }
        ss12 + c2 * alp12
      }

Geodesics on the same ellipsoid that compute only `outputs`, for
speed: about 10% for the inverse problem and 30 to 40% for the direct
one, with only the distance and azimuths, or only points.

      public withOutputs(outputs: GeodesicOutputs): Geodesic { new Geodesic(ellipsoid, outputs) }

The geodesic from `point1` to `point2`: its length and azimuths, and the
rest of a `GeodesicResult`, as `outputs` asks. Any NaN input, or a
latitude outside [-90, 90], gives NaN outputs.

      public inverse(point1: LatLon, point2: LatLon): GeodesicResult {
        let lat1 = point1.lat;
        let lon1 = point1.lon;
        let lat2 = point2.lat;
        let lon2 = point2.lon;
        if (isNan(latFix(lat1)) || isNan(latFix(lat2)) || !isFinite(lon1) || !isFinite(lon2)) {
          return new GeodesicResult(
            new LatLon(latFix(lat1), lon1), NaN, new LatLon(latFix(lat2), lon2), NaN,
            NaN, NaN, NaN, NaN, NaN, NaN,
          );
        }
        let r = genInverse(lat1, lon1, lat2, lon2, outputs);
        let azimuths = outputs.azimuths;
        let scales = outputs.scales;
        new GeodesicResult(
          reduced(point1), if (azimuths) { atan2d(r.salp1, r.calp1) } else { NaN },
          reduced(point2), if (azimuths) { atan2d(r.salp2, r.calp2) } else { NaN },
          if (outputs.distance) { r.s12 } else { NaN }, r.a12,
          if (outputs.reducedLength) { r.m12 } else { NaN },
          if (scales) { r.mm12 } else { NaN }, if (scales) { r.mm21 } else { NaN },
          if (outputs.area) { r.ss12 } else { NaN },
        )
      }

Where a geodesic from `point1`, starting at azimuth `azi1`, is after
distance `s12` (negative goes backward).

      public direct(point1: LatLon, azi1: Float64, s12: Float64): GeodesicResult {
        line(point1, azi1).position(s12)
      }

The geodesic from a point at an azimuth, to find many points along.

      public line(point1: LatLon, azi1: Float64): GeodesicLine {
        new GeodesicLine(this, point1, azi1)
      }

The geodesic between two points, as a line whose `distance` and `arc`
reach `point2`.

      public inverseLine(point1: LatLon, point2: LatLon): GeodesicLine {
        let r = genInverse(point1.lat, point1.lon, point2.lat, point2.lon, distanceOnly);
        {
          class: GeodesicLine,
          geodesic: this,
          point1: point1,
          azi1: atan2d(r.salp1, r.calp1),
          salp1: r.salp1,
          calp1: r.calp1,
          distance: r.s12,
          arc: r.a12,
        }
      }

`count` points evenly spaced along the geodesic between two points,
both ends included, as they were given (with longitudes reduced).

      public waypoints(point1: LatLon, point2: LatLon, count: Int): List<LatLon> {
        let points = new ListBuilder<LatLon>();
        if (count <= 0) { return points.toList(); }
        points.add(reduced(point1));
        if (count == 1) { return points.toList(); }
        let l = inverseLine(point1, point2);
        let steps = (count - 1).toFloat64();
        for (var i = 1; i < count - 1; i += 1) {
          points.add(l.position(l.distance * i.toFloat64() / steps).point2);
        }
        points.add(reduced(point2));
        points.toList()
      }

A polygon (or, with `polyline`, a line of several segments) on this
ellipsoid, to build up point by point; see [polygons](polygon.temper.md).

      public polygon(): PolygonArea { new PolygonArea(this, false) }
      public polyline(): PolygonArea { new PolygonArea(this, true) }

The perimeter and area of the polygon through `points`, in order: the
area is positive counterclockwise.

      public polygonArea(points: Listed<LatLon>): PolygonResult {
        let p = polygon();
        for (var i = 0; i < points.length; i += 1) { p.addPoint(points[i]); }
        p.compute()
      }

      // Internal pieces, for lines.
      public get semiMinor(): Float64 { b }
      public get f1value(): Float64 { f1 }
      public get ep2value(): Float64 { ep2 }
      public get e2value(): Float64 { e2 }
      public get c2value(): Float64 { c2 }
    }

A point with its longitude reduced to [-180, 180]: the point itself
when it already is, so results share the caller's points.

    let reduced(p: LatLon): LatLon {
      let lon = angNormalize(p.lon);
      if (lon == p.lon) { p } else { new LatLon(p.lat, lon) }
    }

## Lines

A geodesic from a point at an azimuth, set up once, so many points
along it cost little each. `distance` and `arc` reach the far end, for
lines made by `inverseLine` (NaN otherwise).

    export class GeodesicLine {
      /** The start, as given, but NaN for a latitude outside [-90, 90]. */
      public point1: LatLon;
      public azi1: Float64;
      public distance: Float64;
      public arc: Float64;
      private geodesic: Geodesic;
      // point1, with its longitude reduced, for results.
      private start: LatLon;
      private salp1: Float64;
      private calp1: Float64;
      private a: Float64;
      private f: Float64;
      private b: Float64;
      private c2: Float64;
      private f1: Float64;
      private dn1: Float64;
      private salp0: Float64;
      private calp0: Float64;
      private ssig1: Float64;
      private csig1: Float64;
      private somg1: Float64;
      private comg1: Float64;
      private k2: Float64;
      private a1m1: Float64;
      private c1a: List<Float64>;
      private b11: Float64;
      private stau1: Float64;
      private ctau1: Float64;
      private c1pa: List<Float64>;
      private a2m1: Float64;
      private c2a: List<Float64>;
      private b21: Float64;
      private c3a: List<Float64>;
      private a3c: Float64;
      private b31: Float64;
      private c4a: List<Float64>;
      private a4: Float64;
      private b41: Float64;
      private outputs: GeodesicOutputs;
      // The reduced length and scales, which share their series.
      private full: Boolean;

`salp1` and `calp1`, when not NaN, give the azimuth exactly, as the
inverse problem found it; `distance` and `arc` reach the far end.
Positions have the geodesic's `outputs`.

      public constructor(
        geodesic: Geodesic, point1: LatLon, azi1: Float64,
        salp1: Float64 = NaN, calp1: Float64 = NaN, distance: Float64 = NaN, arc: Float64 = NaN,
      ) {
        let e = geodesic.ellipsoid;
        this.geodesic = geodesic;
        this.a = e.a;
        this.f = e.f;
        this.b = e.b;
        this.c2 = geodesic.c2value;
        this.f1 = 1.0 - e.f;
        let lat1 = latFix(point1.lat);
        let p1 = if (lat1 == point1.lat) { point1 } else { new LatLon(lat1, point1.lon) };
        this.point1 = p1;
        this.start = reduced(p1);
        this.distance = distance;
        this.arc = arc;
        let outputs = geodesic.outputs;
        this.outputs = outputs;
        let full = outputs.reducedLength || outputs.scales;
        this.full = full;
        var sa = salp1;
        var ca = calp1;
        if (isNan(salp1) || isNan(calp1)) {
          this.azi1 = angNormalize(azi1);
          let sc = sincosd(angRound(azi1));
          sa = sc.s;
          ca = sc.c;
        } else {
          this.azi1 = azi1;
        }
        this.salp1 = sa;
        this.calp1 = ca;
        let p = sincosd(angRound(latFix(lat1)));
        let q = norm2(p.s * (1.0 - e.f), p.c);
        let sbet1 = q.s;
        let cbet1 = q.c.max(tiny);
        this.dn1 = (1.0 + e.ep2 * sq(sbet1)).sqrt();
        let salp0 = sa * cbet1;
        let calp0 = hypot(ca, sa * sbet1);
        this.salp0 = salp0;
        this.calp0 = calp0;
        this.somg1 = salp0 * sbet1;
        let c1 = if (!isZero(sbet1) || !isZero(ca)) { cbet1 * ca } else { 1.0 };
        this.comg1 = c1;
        let u = norm2(sbet1, c1);
        let ssig1 = u.s;
        let csig1 = u.c;
        this.ssig1 = ssig1;
        this.csig1 = csig1;
        let k2 = sq(calp0) * e.ep2;
        this.k2 = k2;
        let eps = k2 / (2.0 * (1.0 + (1.0 + k2).sqrt()) + k2);
        this.a1m1 = a1m1f(eps);
        let c1a = newSeries(order + 1);
        cSeries(c1Coeff, eps, c1a);
        this.c1a = c1a.toList();
        let b11 = sinCosSeries(true, ssig1, csig1, c1a);
        this.b11 = b11;
        let s = b11.sin();
        let c = b11.cos();
        this.stau1 = ssig1 * c + csig1 * s;
        this.ctau1 = csig1 * c - ssig1 * s;
        let c1pa = newSeries(order + 1);
        cSeries(c1pCoeff, eps, c1pa);
        this.c1pa = c1pa.toList();
        let c2a = newSeries(if (full) { order + 1 } else { 0 });
        if (full) { cSeries(c2Coeff, eps, c2a); }
        this.a2m1 = if (full) { a2m1f(eps) } else { NaN };
        this.c2a = c2a.toList();
        this.b21 = if (full) { sinCosSeries(true, ssig1, csig1, c2a) } else { NaN };
        let c3a = newSeries(order);
        geodesic.c3f(eps, c3a);
        this.c3a = c3a.toList();
        this.a3c = -e.f * salp0 * geodesic.a3f(eps);
        this.b31 = sinCosSeries(true, ssig1, csig1, c3a);
        let area = outputs.area;
        let c4a = newSeries(if (area) { order } else { 0 });
        if (area) { geodesic.c4f(eps, c4a); }
        this.c4a = c4a.toList();
        this.a4 = if (area) { sq(e.a) * calp0 * salp0 * e.e2 } else { NaN };
        this.b41 = if (area) { sinCosSeries(false, ssig1, csig1, c4a) } else { NaN };
      }

The point at distance `s12` along the line.

      public position(s12: Float64): GeodesicResult { genPosition(false, s12, false) }

The same, but with `point2`'s longitude unrolled: `point1`'s plus how
far east the line went, so a line once around the Earth ends 360° on,
as polygons need.

      public unrolledPosition(s12: Float64): GeodesicResult { genPosition(false, s12, true) }

The point at arc length `a12` degrees along the line, on the auxiliary
sphere.

      public arcPosition(a12: Float64): GeodesicResult { genPosition(true, a12, false) }

      private genPosition(arcmode: Boolean, s12a12: Float64, unroll: Boolean): GeodesicResult {
        var b12 = 0.0;
        var ab1 = 0.0;
        var sig12 = 0.0;
        var ssig12 = 0.0;
        var csig12 = 0.0;
        if (arcmode) {
          sig12 = toRadians(s12a12);
          let sc = sincosd(s12a12);
          ssig12 = sc.s;
          csig12 = sc.c;
        } else {
          var tau12 = s12a12 / (b * (1.0 + a1m1));
          if (!isFinite(tau12)) { tau12 = NaN; }
          let s = tau12.sin();
          let c = tau12.cos();
          b12 = -sinCosSeries(true, stau1 * c + ctau1 * s, ctau1 * c - stau1 * s, c1pa);
          sig12 = tau12 - (b12 - b11);
          ssig12 = sig12.sin();
          csig12 = sig12.cos();
          if (f.abs() > 0.01) {
            let ssig2 = ssig1 * csig12 + csig1 * ssig12;
            let csig2 = csig1 * csig12 - ssig1 * ssig12;
            b12 = sinCosSeries(true, ssig2, csig2, c1a);
            let serr = (1.0 + a1m1) * (sig12 + (b12 - b11)) - s12a12 / b;
            sig12 = sig12 - serr / (1.0 + k2 * sq(ssig2)).sqrt();
            ssig12 = sig12.sin();
            csig12 = sig12.cos();
          }
        }
        let ssig2 = ssig1 * csig12 + csig1 * ssig12;
        var csig2 = csig1 * csig12 - ssig1 * ssig12;
        let dn2 = (1.0 + k2 * sq(ssig2)).sqrt();
        if (arcmode || f.abs() > 0.01) {
          b12 = sinCosSeries(true, ssig2, csig2, c1a);
        }
        ab1 = (1.0 + a1m1) * (b12 - b11);
        let sbet2 = calp0 * ssig2;
        var cbet2 = hypot(salp0, calp0 * csig2);
        if (isZero(cbet2)) {
          cbet2 = tiny;
          csig2 = tiny;
        }
        let salp2 = salp0;
        let calp2 = calp0 * csig2;
        let s12 = if (arcmode) { b * ((1.0 + a1m1) * sig12 + ab1) } else { s12a12 };
        let somg2 = salp0 * ssig2;
        let comg2 = csig2;
        let omg12 = if (unroll) {
          let e = copySign(1.0, salp0);
          e * (sig12 - (ssig2.atan2(csig2) - ssig1.atan2(csig1)) + ((e * somg2).atan2(comg2) - (e * somg1).atan2(comg1)))
        } else {
          (somg2 * comg1 - comg2 * somg1).atan2(comg2 * comg1 + somg2 * somg1)
        };
        let lam12 = omg12 + a3c * (sig12 + (sinCosSeries(true, ssig2, csig2, c3a) - b31));
        let lon12 = toDegrees(lam12);
        let lon1 = point1.lon;
        let lon2 = if (unroll) { lon1 + lon12 } else { angNormalize(angNormalize(lon1) + angNormalize(lon12)) };
        let lat2 = atan2d(sbet2, f1 * cbet2);
        let azi2 = atan2d(salp2, calp2);
        let a12 = if (arcmode) { s12a12 } else { toDegrees(sig12) };
        var m12 = NaN;
        var mm12 = NaN;
        var mm21 = NaN;
        if (full) {
          let b22 = sinCosSeries(true, ssig2, csig2, c2a);
          let ab2 = (1.0 + a2m1) * (b22 - b21);
          let j12 = (a1m1 - a2m1) * sig12 + (ab1 - ab2);
          if (outputs.reducedLength) {
            m12 = b * ((dn2 * (csig1 * ssig2) - dn1 * (ssig1 * csig2)) - csig1 * csig2 * j12);
          }
          if (outputs.scales) {
            let t = k2 * (ssig2 - ssig1) * (ssig2 + ssig1) / (dn1 + dn2);
            mm12 = csig12 + (t * ssig2 - csig2 * j12) * ssig1 / dn1;
            mm21 = csig12 - (t * ssig1 - csig1 * j12) * ssig2 / dn2;
          }
        }
        let point2 = new LatLon(lat2, lon2);
        if (!outputs.area) {
          return new GeodesicResult(start, azi1, point2, azi2, s12, a12, m12, mm12, mm21, NaN);
        }
        let b42 = sinCosSeries(false, ssig2, csig2, c4a);
        var salp12 = 0.0;
        var calp12 = 0.0;
        if (isZero(calp0) || isZero(salp0)) {
          salp12 = salp2 * calp1 - calp2 * salp1;
          calp12 = calp2 * calp1 + salp2 * salp1;
        } else {
          salp12 = calp0 * salp0 * (if (!(csig12 > 0.0)) {
            csig1 * (1.0 - csig12) + ssig12 * ssig1
          } else {
            ssig12 * (csig1 * ssig12 / (1.0 + csig12) + ssig1)
          });
          calp12 = sq(salp0) + sq(calp0) * csig1 * csig2;
        }
        let area = c2 * salp12.atan2(calp12) + a4 * (b42 - b41);
        new GeodesicResult(start, azi1, point2, azi2, s12, a12, m12, mm12, mm21, area)
      }
    }

## Tests

Hand-picked cases from GeographicLib's own tests (Charles Karney, MIT;
see NOTICE): twenty random WGS84 geodesics with every output, and the
`GeodSolve` regression cases for the corners that broke some
implementation once: nearly antipodal points, the poles, the equator,
prolate and very flattened ellipsoids, NaN, and tiny distances. The
[conformance tests](geodtest.temper.md) add a sample of Karney's test
set.

    let close(a: Float64, b: Float64, tol: Float64): Boolean {
      (a - b).abs() <= tol
    }

    let lonClose(a: Float64, b: Float64, tol: Float64): Boolean {
      angDiff(a, b).s.abs() <= tol
    }

    let geod = wgs84.geodesic();

    let prolate = (Ellipsoid.fromFlattening(6.4e6, -1.0 / 150.0) orelse panic()).geodesic();

Each case is lat1, lon1, azi1, lat2, lon2, azi2, s12, a12, m12, M12,
M21, S12; `lon2` is unrolled, so it's compared modulo 360.

    let cases: List<List<Float64>> = [
      [35.60777, -139.44815, 111.09874842956033, -11.17491, -69.95921, 129.28927088970877, 8935244.56048183, 80.50729714281974, 6273170.205530384, 0.16606318447386068, 0.16479116945612937, 12841384694976.432], [55.52454, 106.05087, 22.0200598809828, 77.03196, 197.18234, 109.11204111067151, 4105086.171392441, 36.89274069044589, 3828869.3344387608, 0.8007634960809261, 0.8010100698420101, 61674961290615.62], [-21.97856, 142.59065, -32.44456876433189, 41.84138, 98.56635, -41.84359951440466, 8394328.894657671, 75.62930491011522, 6161154.577311061, 0.2481633923395038, 0.24930251203627893, -6637997720646.717], [-66.99028, 112.2363, 173.73491240878403, -12.70631, 285.90344, 2.512956620913668, 11150344.231208025, 100.27863418115575, 6289939.567044669, -0.17199490274700385, -0.17722569526345708, -121287239862139.75], [-17.42761, 173.34268, -159.03355766119293, -15.84784, 5.93557, -20.78748465153699, 16076603.163118068, 144.64010881028625, 3732902.1583877187, -0.8127363870007047, -0.8129980051915447, 97825992354058.7], [32.84994, 48.28919, 150.492927788122, -56.28556, 202.29132, 48.11344939981676, 16727068.943816446, 150.5657999854666, 3147838.191018094, -0.8733491808692313, -0.8650503676711063, -72445258525585.02], [6.96833, 52.74123, 92.58158538631771, -7.39675, 206.17291, 90.72169216592391, 17102477.249695837, 154.14736623911355, 2772035.616991758, -0.8999128252030245, -0.8998689217711074, -1311796973197.995], [-50.56724, -16.30485, -105.43967990759016, -33.56571, -94.97412, -47.34854783565033, 6455670.511866869, 58.083719495371255, 5409150.7979815835, 0.5305350803599727, 0.529887226444366, 41071447902810.05], [-58.93002, -8.90775, 140.96539790250068, -8.91104, 133.13503, 19.255429433416598, 11756066.021986462, 105.75569124140688, 6151101.227070854, -0.26548622269867184, -0.2706848387451074, -86143460552774.73], [-68.82867, -74.28391, 93.77434776311487, -50.63005, -8.36685, 34.65564085411343, 3956936.926063544, 35.572254987389286, 3708890.9544062656, 0.8144396373638351, 0.8142085981535834, -41845309450093.79], [-10.62672, -32.0898, -86.42671328674776, 5.883, -134.31681, -80.47378097103487, 11470869.386456301, 103.38739563450406, 6184411.662265971, -0.23138683500430238, -0.2315509762228679, 4198803992123.548], [-21.76221, 166.90563, 29.31942120693643, 48.72884, 213.97627, 43.50867194641017, 9098627.398655491, 81.96347671612196, 6299240.916699228, 0.13965943368590333, 0.14152969707656796, 10024709850277.477], [-19.79938, -174.47484, 71.16727578017154, -11.99349, -154.35109, 65.58909977519923, 2319004.860116939, 20.896611684802387, 2267960.8703918327, 0.9342700186712585, 0.9342488713503279, -3935477535005.785], [-11.95887, -116.94513, 92.71261983045255, 4.57352, 7.16501, 78.64960934409585, 13834722.580140138, 124.68868416108977, 5228093.177931598, -0.5687935675566647, -0.5691873195239722, -9919582785894.854], [-87.85331, 85.66836, -65.12031304024275, 66.48646, 16.09921, -4.888658719272296, 17286615.314714465, 155.58592449699137, 2635887.472911018, -0.9069797577139858, -0.9109560888304277, 42667211366919.53], [1.74708, 128.32011, -101.58484363117385, -11.16617, 11.87109, -86.32579329643748, 12942901.124134742, 116.65051248430186, 5682744.841327057, -0.44857868222697644, -0.4482449034000773, 10763055294345.652], [-25.72959, -144.90758, -153.6474686931172, -57.70581, -269.17879, -48.34398315887649, 9413446.745245311, 84.6645338384043, 6356176.689888128, 0.09492245755254702, 0.09737058264766572, 74515122850712.44], [-41.22777, 122.32875, 14.285113402275739, -7.57291, 130.37946, 10.805303085187369, 3812686.035106021, 34.34330804743883, 3588703.8812128855, 0.8260522259321789, 0.825721582009202, -2456961531057.857], [11.01307, 138.25278, 79.43682622782374, 6.62726, 247.05981, 103.70809021552266, 11911190.819018409, 107.34166995411458, 6070904.722786735, -0.297676089236574, -0.2978514339025232, 17121631423099.695], [-29.47124, 95.14681, -163.77913044168838, -27.46601, -69.15955, -15.90933594555497, 13487015.838114548, 121.29402671574228, 5481428.994573639, -0.5152722554537326, -0.5155658796472179, 104679964020340.31]
    ];

    test("inverse, all outputs") {
      for (let c of cases) {
        let r = geod.inverse(new LatLon(c[0], c[1]), new LatLon(c[3], c[4]));
        assert(close(r.azi1, c[2], 1.0e-13));
        assert(close(r.azi2, c[5], 1.0e-13));
        assert(close(r.s12, c[6], 1.0e-8));
        assert(close(r.a12, c[7], 1.0e-13));
        assert(close(r.m12, c[8], 1.0e-8));
        assert(close(r.scale12, c[9], 1.0e-15));
        assert(close(r.scale21, c[10], 1.0e-15));
        assert(close(r.area12, c[11], 0.1));
      }
    }

    test("direct, all outputs") {
      for (let c of cases) {
        let r = geod.direct(new LatLon(c[0], c[1]), c[2], c[6]);
        assert(close(r.point2.lat, c[3], 1.0e-13));
        assert(lonClose(r.point2.lon, c[4], 1.0e-13));
        assert(close(r.azi2, c[5], 1.0e-13));
        assert(close(r.a12, c[7], 1.0e-13));
        assert(close(r.m12, c[8], 1.0e-8));
        assert(close(r.scale12, c[9], 1.0e-15));
        assert(close(r.scale21, c[10], 1.0e-15));
        assert(close(r.area12, c[11], 0.1));
      }
    }

    test("arc direct") {
      for (let c of cases) {
        let r = geod.line(new LatLon(c[0], c[1]), c[2]).arcPosition(c[7]);
        assert(close(r.point2.lat, c[3], 1.0e-13));
        assert(lonClose(r.point2.lon, c[4], 1.0e-13));
        assert(close(r.s12, c[6], 1.0e-8));
      }
    }

Output masks: each output asked for alone, or a few together, is the
full result's bit for bit, and the rest are NaN. The points and `a12`
always come back, and so do the direct problem's distance and
azimuths.

    let masks: List<GeodesicOutputs> = [
      { class: GeodesicOutputs, distance: true },
      { class: GeodesicOutputs, azimuths: true },
      { class: GeodesicOutputs, reducedLength: true },
      { class: GeodesicOutputs, scales: true },
      { class: GeodesicOutputs, area: true },
      { class: GeodesicOutputs, distance: true, azimuths: true },
      { class: GeodesicOutputs, distance: true, area: true },
      { class: GeodesicOutputs, reducedLength: true, scales: true },
      new GeodesicOutputs(),
      allGeodesicOutputs,
    ];

    let maskedAs(want: Boolean, got: Float64, full: Float64): Boolean {
      if (want) { got == full } else { isNan(got) }
    }

    let maskProblem(o: GeodesicOutputs, r: GeodesicResult, full: GeodesicResult, direct: Boolean): Boolean {
      !(
        r.point1.lat == full.point1.lat && r.point1.lon == full.point1.lon &&
        r.point2.lat == full.point2.lat && r.point2.lon == full.point2.lon && r.a12 == full.a12 &&
        maskedAs(direct || o.distance, r.s12, full.s12) &&
        maskedAs(direct || o.azimuths, r.azi1, full.azi1) &&
        maskedAs(direct || o.azimuths, r.azi2, full.azi2) &&
        maskedAs(o.reducedLength, r.m12, full.m12) &&
        maskedAs(o.scales, r.scale12, full.scale12) &&
        maskedAs(o.scales, r.scale21, full.scale21) &&
        maskedAs(o.area, r.area12, full.area12)
      )
    }

The twenty cases, then the special paths: along a meridian and the
equator, short lines, nearly antipodal points, the poles, a prolate
ellipsoid, and NaN.

    let maskPairs: List<List<Float64>> = [
      [10.0, 20.0, 30.0, 20.0], [0.0, 0.0, 0.0, 90.0], [36.493349428792, 0.0, 36.49334942879201, 0.0000008],
      [1.0, 2.0, 1.01, 2.02], [0.0, 0.0, 0.5, 179.5], [-90.0, 0.0, 90.0, 30.0], [89.0, 0.0, -89.0, 180.0],
      [NaN, 0.0, 1.0, 2.0], [0.07476, 0.0, -0.07476, 180.0],
    ];

    test("inverse and direct: output masks") {
      let failures = new ListBuilder<String>();
      let pairs = new ListBuilder<List<Float64>>();
      for (let c of cases) { pairs.add([c[0], c[1], c[3], c[4]]); }
      for (let c of maskPairs) { pairs.add(c); }
      for (let g of [geod, prolate]) {
        for (let c of pairs.toList()) {
          let p1 = new LatLon(c[0], c[1]);
          let p2 = new LatLon(c[2], c[3]);
          let full = g.inverse(p1, p2);
          let dfull = g.direct(p1, full.azi1, full.s12);
          let afull = g.line(p1, full.azi1).arcPosition(full.a12);
          for (var k = 0; k < masks.length; k += 1) {
            let o = masks[k];
            let at = "mask ${k.toString()} at ${c[0].toString()} ${c[1].toString()} ${c[2].toString()} ${c[3].toString()}";
            let m = g.withOutputs(o);
            if (maskProblem(o, m.inverse(p1, p2), full, false)) { failures.add("inverse ${at}"); }
            if (maskProblem(o, m.direct(p1, full.azi1, full.s12), dfull, true)) { failures.add("direct ${at}"); }
            if (maskProblem(o, m.line(p1, full.azi1).arcPosition(full.a12), afull, true)) { failures.add("arc ${at}"); }
            let l = m.inverseLine(p1, p2);
            if (maskProblem(o, l.position(l.distance), g.inverseLine(p1, p2).position(l.distance), true)) {
              failures.add("inverseLine ${at}");
            }
          }
        }
      }
      assert(failures.length == 0) { failures.toList().join("; ") { (s: String): String => s } }
      let m = geod.withOutputs(masks[0]);
      assert(m.ellipsoid.a == geod.ellipsoid.a && m.ellipsoid.f == geod.ellipsoid.f);
      assert(m.outputs.distance && !m.outputs.area && geod.outputs.area && geod.outputs.scales);
    }

    test("GeodSolve0, 1: JFK to CDG") {
      let r = geod.inverse(new LatLon(40.6, -73.8), new LatLon(49.01666667, 2.55));
      assert(close(r.azi1, 53.47022, 0.5e-5) && close(r.azi2, 111.59367, 0.5e-5));
      assert(close(r.s12, 5853226.0, 0.5));
      let d = geod.direct(new LatLon(40.63972222, -73.77888889), 53.5, 5850.0e3);
      assert(close(d.point2.lat, 49.01467, 0.5e-5) && close(d.point2.lon, 2.56106, 0.5e-5));
      assert(close(d.azi2, 111.62947, 0.5e-5));
    }

    test("GeodSolve2: prolate, nearly antipodal") {
      let r = prolate.inverse(new LatLon(0.07476, 0.0), new LatLon(-0.07476, 180.0));
      assert(close(r.azi1, 90.00078, 0.5e-5) && close(r.azi2, 90.00078, 0.5e-5));
      assert(close(r.s12, 20106193.0, 0.5));
      let s = prolate.inverse(new LatLon(0.1, 0.0), new LatLon(-0.1, 180.0));
      assert(close(s.azi1, 90.00105, 0.5e-5) && close(s.s12, 20106193.0, 0.5));
    }

    test("GeodSolve4: tiny distance") {
      let r = geod.inverse(new LatLon(36.493349428792, 0.0), new LatLon(36.49334942879201, 0.0000008));
      assert(close(r.s12, 0.072, 0.5e-3));
    }

    test("GeodSolve5: through the pole") {
      let d = geod.direct(new LatLon(0.01777745589997, 30.0), 0.0, 10.0e6);
      assert(close(d.point2.lat, 90.0, 0.5e-5));
      if (d.point2.lon < 0.0) {
        assert(close(d.point2.lon, -150.0, 0.5e-5) && close(d.azi2.abs(), 180.0, 0.5e-5));
      } else {
        assert(close(d.point2.lon, 30.0, 0.5e-5) && close(d.azi2, 0.0, 0.5e-5));
      }
    }

    test("GeodSolve6, 9, 10, 11: nearly antipodal") {
      assert(close(geod.inverse(new LatLon(88.202499451857, 0.0), new LatLon(-88.202499451857, 179.981022032992859592)).s12, 20003898.214, 0.5e-3));
      assert(close(geod.inverse(new LatLon(89.262080389218, 0.0), new LatLon(-89.262080389218, 179.992207982775375662)).s12, 20003925.854, 0.5e-3));
      assert(close(geod.inverse(new LatLon(89.333123580033, 0.0), new LatLon(-89.333123580032997687, 179.99295812360148422)).s12, 20003926.881, 0.5e-3));
      assert(close(geod.inverse(new LatLon(56.320923501171, 0.0), new LatLon(-56.320923501171, 179.664747671772880215)).s12, 19993558.287, 0.5e-3));
      assert(close(geod.inverse(new LatLon(52.784459512564, 0.0), new LatLon(-52.784459512563990912, 179.634407464943777557)).s12, 19991596.095, 0.5e-3));
      assert(close(geod.inverse(new LatLon(48.522876735459, 0.0), new LatLon(-48.52287673545898293, 179.599720456223079643)).s12, 19989144.774, 0.5e-3));
    }

    test("GeodSolve12: a very prolate ellipsoid") {
      let g = (Ellipsoid.fromFlattening(89.8, -1.83) orelse panic()).geodesic();
      let r = g.inverse(new LatLon(0.0, 0.0), new LatLon(-10.0, 160.0));
      assert(close(r.azi1, 120.27, 1.0e-2) && close(r.azi2, 105.15, 1.0e-2));
      assert(close(r.s12, 266.7, 1.0e-1));
    }

    test("GeodSolve14, 55: NaN in, NaN out") {
      let r = geod.inverse(new LatLon(0.0, 0.0), new LatLon(1.0, NaN));
      assert(isNan(r.azi1) && isNan(r.azi2) && isNan(r.s12));
      let s = geod.inverse(new LatLon(NaN, 0.0), new LatLon(0.0, 90.0));
      assert(isNan(s.azi1) && isNan(s.azi2) && isNan(s.s12));
      let t = geod.inverse(new LatLon(NaN, 0.0), new LatLon(90.0, 9.0));
      assert(isNan(t.azi1) && isNan(t.s12));
    }

    test("GeodSolve15, 26: areas on prolate and sphere") {
      assert(close(prolate.direct(new LatLon(1.0, 2.0), 3.0, 4.0).area12, 23700.0, 0.5));
      let sphere = (Ellipsoid.sphere(6.4e6) orelse panic()).geodesic();
      assert(close(sphere.inverse(new LatLon(1.0, 2.0), new LatLon(3.0, 4.0)).area12, 49911046115.0, 0.5));
    }

    test("GeodSolve17, 29: longitudes are normalized") {
      let d = geod.direct(new LatLon(40.0, -75.0), -10.0, 2.0e7);
      assert(close(d.point2.lat, -39.0, 1.0) && close(d.point2.lon, 105.0, 1.0) && close(d.azi2, -170.0, 1.0));
      let p = geod.line(new LatLon(40.0, -75.0), -10.0).position(2.0e7);
      assert(close(p.point2.lon, 105.0, 1.0));
      let r = geod.inverse(new LatLon(0.0, 539.0), new LatLon(0.0, 181.0));
      assert(close(r.point1.lon, 179.0, 1.0e-10) && close(r.point2.lon, -179.0, 1.0e-10));
      assert(close(r.s12, 222639.0, 0.5));
    }

    test("GeodSolve28: f = 0.1") {
      let g = (Ellipsoid.fromFlattening(6.4e6, 0.1) orelse panic()).geodesic();
      assert(close(g.direct(new LatLon(1.0, 2.0), 10.0, 5.0e6).a12, 48.55570690, 0.5e-8));
    }

    test("GeodSolve33: along the equator") {
      let a = geod.inverse(new LatLon(0.0, 0.0), new LatLon(0.0, 179.0));
      assert(close(a.azi1, 90.0, 0.5e-5) && close(a.azi2, 90.0, 0.5e-5) && close(a.s12, 19926189.0, 0.5));
      let b = geod.inverse(new LatLon(0.0, 0.0), new LatLon(0.0, 179.5));
      assert(close(b.azi1, 55.96650, 0.5e-5) && close(b.azi2, 124.03350, 0.5e-5) && close(b.s12, 19980862.0, 0.5));
      let c = geod.inverse(new LatLon(0.0, 0.0), new LatLon(0.0, 180.0));
      assert(close(c.azi1, 0.0, 0.5e-5) && close(c.azi2.abs(), 180.0, 0.5e-5) && close(c.s12, 20003931.0, 0.5));
      let d = geod.inverse(new LatLon(0.0, 0.0), new LatLon(1.0, 180.0));
      assert(close(d.azi1, 0.0, 0.5e-5) && close(d.s12, 19893357.0, 0.5));
      let s = (Ellipsoid.sphere(6.4e6) orelse panic()).geodesic();
      assert(close(s.inverse(new LatLon(0.0, 0.0), new LatLon(0.0, 179.0)).s12, 19994492.0, 0.5));
      let e = s.inverse(new LatLon(0.0, 0.0), new LatLon(0.0, 180.0));
      assert(close(e.azi1, 0.0, 0.5e-5) && close(e.s12, 20106193.0, 0.5));
      let p = (Ellipsoid.fromFlattening(6.4e6, -1.0 / 300.0) orelse panic()).geodesic();
      let f = p.inverse(new LatLon(0.0, 0.0), new LatLon(0.0, 180.0));
      assert(close(f.azi1, 90.0, 0.5e-5) && close(f.s12, 20106193.0, 0.5));
      let g = p.inverse(new LatLon(0.0, 0.0), new LatLon(0.5, 180.0));
      assert(close(g.azi1, 33.02493, 0.5e-5) && close(g.azi2, 146.97364, 0.5e-5) && close(g.s12, 20082617.0, 0.5));
      let h = p.inverse(new LatLon(0.0, 0.0), new LatLon(1.0, 180.0));
      assert(close(h.azi1, 0.0, 0.5e-5) && close(h.s12, 20027270.0, 0.5));
    }

    test("GeodSolve59: nearly antipodal, tight") {
      let r = geod.inverse(new LatLon(5.0, 0.00000000000001), new LatLon(10.0, 180.0));
      assert(close(r.azi1, 0.000000000000035, 1.5e-14));
      assert(close(r.azi2, 179.99999999999996, 1.5e-14));
      assert(close(r.s12, 18345191.174332713, 5.0e-9));
    }

    test("GeodSolve61, 66: lines from inverse") {
      let d = geod.direct(new LatLon(45.0, 0.0), -0.000000000000000003, 1.0e7);
      assert(close(d.point2.lat, 45.30632, 0.5e-5) && close(d.point2.lon.abs(), 180.0, 0.5e-5) && close(d.azi2.abs(), 180.0, 0.5e-5));
      let line = geod.inverseLine(new LatLon(-5.0, -0.000000000000002), new LatLon(-10.0, 180.0));
      let p = line.position(2.0e7);
      assert(close(p.point2.lat, 4.96445, 0.5e-5) && close(p.point2.lon.abs(), 180.0, 0.5e-5) && close(p.azi2, 0.0, 0.5e-5));
      let q = line.position(0.5 * line.distance);
      assert(close(q.point2.lat, -87.52461, 0.5e-5) && close(q.point2.lon, 0.0, 0.5e-5) && close(q.azi2.abs(), 180.0, 0.5e-5));
    }

    test("GeodSolve65: area along an inverse line") {
      let line = geod.inverseLine(new LatLon(30.0, -0.000000000000000001), new LatLon(-31.0, 180.0));
      let p = line.position(1.0e7);
      assert(close(p.point2.lat, -60.23169, 0.5e-5) && close(p.a12, 90.06544, 0.5e-5));
      assert(close(p.m12, 6363636.0, 0.5) && close(p.scale21, 0.0013749, 0.5e-7) && close(p.area12, 0.0, 0.5));
      let q = line.position(2.0e7);
      assert(close(q.point2.lat, -30.03547, 0.5e-5) && close(q.a12, 179.96459, 0.5e-5));
      assert(close(q.m12, 54342.0, 0.5) && close(q.scale21, -0.9954339, 0.5e-7));
      assert(close(q.area12, 127516405431022.0, 0.5));
    }

    test("GeodSolve71, 73: positions and the sign of zero") {
      let line = geod.line(new LatLon(1.0, 2.0), 45.0);
      let p = line.position(0.5e7);
      assert(close(p.point2.lat, 30.92625, 0.5e-5) && close(p.point2.lon, 37.54640, 0.5e-5) && close(p.azi2, 55.43104, 0.5e-5));
      let d = geod.direct(new LatLon(90.0, 10.0), 180.0, -1.0e6);
      assert(close(d.point2.lat, 81.04623, 0.5e-5) && close(d.point2.lon, -170.0, 0.5e-5));
      assert(close(d.azi2, 0.0, 0.5e-5) && !signBit(d.azi2));
    }

    test("GeodSolve74, 76, 78: short, and where Vincenty fails") {
      let r = geod.inverse(new LatLon(54.1589, 15.3872), new LatLon(54.1591, 15.3877));
      assert(close(r.azi1, 55.723110355, 5.0e-9) && close(r.azi2, 55.723515675, 5.0e-9));
      assert(close(r.s12, 39.527686385, 5.0e-9) && close(r.a12, 0.000355495, 5.0e-9));
      assert(close(r.m12, 39.527686385, 5.0e-9) && close(r.scale12, 0.999999995, 5.0e-9));
      assert(close(r.area12, 286698586.30197, 5.0e-4));
      // Vincenty's method doesn't converge for this pair.
      let v = geod.inverse(new LatLon(-(41.0 + 19.0 / 60.0), 174.0 + 49.0 / 60.0), new LatLon(40.0 + 58.0 / 60.0, -(5.0 + 30.0 / 60.0)));
      assert(close(v.azi1, 160.39137649664, 0.5e-11) && close(v.azi2, 19.50042925176, 0.5e-11));
      assert(close(v.s12, 19960543.857179, 0.5e-6));
      let w = geod.inverse(new LatLon(27.2, 0.0), new LatLon(-27.1, 179.5));
      assert(close(w.azi1, 45.82468716758, 0.5e-11) && close(w.azi2, 134.22776532670, 0.5e-11));
      assert(close(w.s12, 19974354.765767, 0.5e-6));
    }

    test("waypoints") {
      let jfk = new LatLon(40.6, -73.8);
      let cdg = new LatLon(49.01666667, 2.55);
      let points = geod.waypoints(jfk, cdg, 5);
      assert(points.length == 5);
      assert(points[0].lat == 40.6 && points[0].lon == -73.8);
      assert(points[4].lat == 49.01666667 && points[4].lon == 2.55);
      let total = geod.inverse(jfk, cdg).s12;
      for (var i = 1; i < 5; i += 1) {
        let s = geod.inverse(jfk, points[i]).s12;
        assert(close(s, total * i.toFloat64() / 4.0, 1.0e-6));
      }
    }

Haversine on the mean-radius sphere against the geodesic: the gap the
sphere functions' docs warn about, up to about 0.56%.

    test("haversine versus Karney") {
      let k = geod.inverse(new LatLon(0.0, 0.0), new LatLon(0.0, 90.0)).s12;
      let h = sphereEarth.distance(new LatLon(0.0, 0.0), new LatLon(0.0, 90.0));
      assert((h - k).abs() / k < 0.0012);
      // North-south at the equator, where the meridian curves least.
      let k2 = geod.inverse(new LatLon(0.0, 0.0), new LatLon(1.0, 0.0)).s12;
      let h2 = sphereEarth.distance(new LatLon(0.0, 0.0), new LatLon(1.0, 0.0));
      assert((h2 - k2) / k2 > 0.005 && (h2 - k2) / k2 < 0.006);
    }

### Other bodies

Direct and inverse geodesics on Mercury, Mars, Jupiter, Saturn, and two
prolate ellipsoids, against [reference values](bodies-cases.temper.md)
computed by numerical integration (`scripts/bodies.py`). The position
error is the chord between the computed and reference points. For the
inverse, the distance must match the reference's, unless the inverse
found a path more than 0.1% shorter (on Jupiter and Saturn, long
reference paths pass their conjugate points, so they aren't the
shortest), and the inverse's own azimuth and distance must lead back to
point 2. The
series are of sixth order in the flattening, so their error grows like
f⁷ times the size of the body: round-off (nanometers) for Mercury, Mars, and prolate
ellipsoids to |f| = 1/50, but about 0.6 mm on Jupiter and 1 cm on
Saturn, whose |f| is near 1/15 and 1/10. The limits are set from that, with room.

    let chord(e: Ellipsoid, point1: LatLon, point2: LatLon): Float64 {
      let p = e.toEcef(new GeodeticPoint(point1.lat, point1.lon, 0.0));
      let q = e.toEcef(new GeodeticPoint(point2.lat, point2.lon, 0.0));
      hypot(hypot(p.x - q.x, p.y - q.y), p.z - q.z)
    }

    let bodyErrors(body: BodyCases): List<Float64> {
      let g = body.ellipsoid.geodesic();
      var direct = 0.0;
      var inverse = 0.0;
      for (let c of body.cases) {
        let d = g.direct(new LatLon(c[0], 0.0), c[1], c[2]);
        direct = direct.max(chord(body.ellipsoid, d.point2, new LatLon(c[3], c[4])));
        let i = g.inverse(new LatLon(c[0], 0.0), new LatLon(c[3], c[4]));
        // Never longer than the reference path, which may not be the
        // shortest once it passes its conjugate point.
        let longer = i.s12 - c[2];
        let s12Error = if (longer > -1.0e-3 * c[2]) { longer.abs() } else { 0.0 };
        // And the inverse's own geodesic must reach point 2.
        let back = g.direct(new LatLon(c[0], 0.0), i.azi1, i.s12);
        let miss = chord(body.ellipsoid, back.point2, new LatLon(c[3], c[4]));
        inverse = inverse.max(s12Error).max(miss).max(longer);
      }
      console.log("${body.name}: direct position ${(direct * 1.0e9).round().toString()} nm, inverse ${(inverse * 1.0e9).round().toString()} nm");
      [direct, inverse]
    }

    test("geodesics on other bodies") {
      let limits = new Map<String, Float64>([
        new Pair("Mercury", 1.0e-7),
        new Pair("Mars", 1.0e-7),
        new Pair("Jupiter", 2.0e-3),
        new Pair("Saturn", 3.0e-2),
        new Pair("prolate, f = -1/150", 1.0e-7),
        new Pair("prolate, f = -1/50", 1.0e-7),
      ]);
      for (let body of bodyCases()) {
        let e = bodyErrors(body);
        let limit = limits.getOr(body.name, 0.0);
        assert(e[0] < limit && e[1] < limit) { "${body.name}: ${e[0].toString()} ${e[1].toString()}" };
      }
    }
