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

Everything about one geodesic, from point 1 to point 2: `s12` is the
distance, `a12` the arc length on the auxiliary sphere in degrees,
`m12` the reduced length, `scale12` and `scale21` the geodesic scales
M12 and M21, and `area12` the area between the geodesic and the
equator, S12, in square meters, positive counterclockwise. Longitudes
are reduced to [-180, 180].

    export class GeodesicResult(
      public lat1: Float64,
      public lon1: Float64,
      public azi1: Float64,
      public lat2: Float64,
      public lon2: Float64,
      public azi2: Float64,
      public s12: Float64,
      public a12: Float64,
      public m12: Float64,
      public scale12: Float64,
      public scale21: Float64,
      public area12: Float64,
    ) {}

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
      1.0, 4.0, 64.0, 0.0, 256.0,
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
      -11.0, -28.0, -192.0, 0.0, 256.0,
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

      public constructor(ellipsoid: Ellipsoid) {
        let a = ellipsoid.a;
        let f = ellipsoid.f;
        let e2 = ellipsoid.e2;
        let n = ellipsoid.n;
        let b = ellipsoid.b;
        this.ellipsoid = ellipsoid;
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

The distance, reduced length, and geodesic scales, on the unit
auxiliary sphere.

      private lengths(
        eps: Float64, sig12: Float64,
        ssig1: Float64, csig1: Float64, dn1: Float64,
        ssig2: Float64, csig2: Float64, dn2: Float64,
        cbet1: Float64, cbet2: Float64,
        c1a: ListBuilder<Float64>, c2a: ListBuilder<Float64>,
      ): Lengths {
        var a1 = a1m1f(eps);
        cSeries(c1Coeff, eps, c1a);
        var a2 = a2m1f(eps);
        cSeries(c2Coeff, eps, c2a);
        let m0x = a1 - a2;
        a2 = 1.0 + a2;
        a1 = 1.0 + a1;
        let b1 = sinCosSeries(true, ssig2, csig2, c1a) - sinCosSeries(true, ssig1, csig1, c1a);
        let s12b = a1 * (sig12 + b1);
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
            let l = lengths(n, Float64.pi + bet12a, sbet1, -cbet1, dn1, sbet2, cbet2, dn2, cbet1, cbet2, c1a, c2a);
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
            let l = lengths(eps, sig12, ssig1, csig1, dn1, ssig2, csig2, dn2, cbet1, cbet2, c1a, c2a);
            dlam12 = l.m12b * f1 / (calp2 * cbet2);
          }
        }
        new Lambda(lam12, salp2, calp2, sig12, ssig1, csig1, ssig2, csig2, eps, domg12, dlam12)
      }

### The inverse problem

      private genInverse(lat1In: Float64, lon1: Float64, lat2In: Float64, lon2: Float64): Inverse {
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
          let l = lengths(n, sig12, ssig1, csig1, dn1, ssig2, csig2, dn2, cbet1, cbet2, c1a, c2a);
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
            let l = lengths(eps, sig12, ssig1, csig1, dn1, ssig2, csig2, dn2, cbet1, cbet2, c1a, c2a);
            s12x = l.s12b * b;
            m12x = l.m12b * b;
            mm12 = l.mm12;
            mm21 = l.mm21;
            a12 = toDegrees(sig12);
            let sd = domg12.sin();
            let cd = domg12.cos();
            somg12 = slam12 * cd - clam12 * sd;
            comg12 = clam12 * cd + slam12 * sd;
          }
        }
        s12 = 0.0 + s12x;
        m12 = 0.0 + m12x;
        // The area.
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
        } else {
          ss12 = 0.0;
        }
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
        ss12 += c2 * alp12;
        ss12 *= swapp * lonsign * latsign;
        ss12 += 0.0;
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

The geodesic from point 1 to point 2: its length and azimuths, and the
rest of a `GeodesicResult`. Any NaN input, or a latitude outside [-90,
90], gives NaN outputs.

      public inverse(lat1: Float64, lon1: Float64, lat2: Float64, lon2: Float64): GeodesicResult {
        if (isNan(latFix(lat1)) || isNan(latFix(lat2)) || !isFinite(lon1) || !isFinite(lon2)) {
          return new GeodesicResult(latFix(lat1), lon1, NaN, latFix(lat2), lon2, NaN, NaN, NaN, NaN, NaN, NaN, NaN);
        }
        let r = genInverse(lat1, lon1, lat2, lon2);
        new GeodesicResult(
          lat1, angNormalize(lon1), atan2d(r.salp1, r.calp1),
          lat2, angNormalize(lon2), atan2d(r.salp2, r.calp2),
          r.s12, r.a12, r.m12, r.mm12, r.mm21, r.ss12,
        )
      }

Where a geodesic from point 1, starting at azimuth `azi1`, is after
distance `s12` (negative goes backward).

      public direct(lat1: Float64, lon1: Float64, azi1: Float64, s12: Float64): GeodesicResult {
        line(lat1, lon1, azi1).position(s12)
      }

The geodesic from a point at an azimuth, to find many points along.

      public line(lat1: Float64, lon1: Float64, azi1: Float64): GeodesicLine {
        new GeodesicLine(this, lat1, lon1, azi1, NaN, NaN, NaN, NaN)
      }

The geodesic between two points, as a line whose `distance` and `arc`
reach point 2.

      public inverseLine(lat1: Float64, lon1: Float64, lat2: Float64, lon2: Float64): GeodesicLine {
        let r = genInverse(lat1, lon1, lat2, lon2);
        let azi1 = atan2d(r.salp1, r.calp1);
        new GeodesicLine(this, lat1, lon1, azi1, r.salp1, r.calp1, r.s12, r.a12)
      }

`count` points evenly spaced along the geodesic between two points,
both ends included, as they were given (with longitudes reduced).

      public waypoints(lat1: Float64, lon1: Float64, lat2: Float64, lon2: Float64, count: Int): List<LatLon> {
        let points = new ListBuilder<LatLon>();
        if (count <= 0) { return points.toList(); }
        points.add(new LatLon(lat1, angNormalize(lon1)));
        if (count == 1) { return points.toList(); }
        let l = inverseLine(lat1, lon1, lat2, lon2);
        let steps = (count - 1).toFloat64();
        for (var i = 1; i < count - 1; i += 1) {
          let p = l.position(l.distance * i.toFloat64() / steps);
          points.add(new LatLon(p.lat2, p.lon2));
        }
        points.add(new LatLon(lat2, angNormalize(lon2)));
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
        for (var i = 0; i < points.length; i += 1) {
          let q = points[i];
          p.addPoint(q.latitude, q.longitude);
        }
        p.compute()
      }

      // Internal pieces, for lines.
      public get semiMinor(): Float64 { b }
      public get f1value(): Float64 { f1 }
      public get ep2value(): Float64 { ep2 }
      public get e2value(): Float64 { e2 }
      public get c2value(): Float64 { c2 }
    }

## Lines

A geodesic from a point at an azimuth, set up once, so many points
along it cost little each. `distance` and `arc` are point 3's, for
lines made by `inverseLine` (NaN otherwise).

    export class GeodesicLine {
      public lat1: Float64;
      public lon1: Float64;
      public azi1: Float64;
      public distance: Float64;
      public arc: Float64;
      private geodesic: Geodesic;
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

`salp1` and `calp1`, when not NaN, give the azimuth exactly, as the
inverse problem found it; `distance` and `arc` are point 3's.

      public constructor(
        geodesic: Geodesic, lat1: Float64, lon1: Float64, azi1: Float64,
        salp1: Float64, calp1: Float64, distance: Float64, arc: Float64,
      ) {
        let e = geodesic.ellipsoid;
        this.geodesic = geodesic;
        this.a = e.a;
        this.f = e.f;
        this.b = e.b;
        this.c2 = geodesic.c2value;
        this.f1 = 1.0 - e.f;
        this.lat1 = latFix(lat1);
        this.lon1 = lon1;
        this.distance = distance;
        this.arc = arc;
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
        this.a2m1 = a2m1f(eps);
        let c2a = newSeries(order + 1);
        cSeries(c2Coeff, eps, c2a);
        this.c2a = c2a.toList();
        this.b21 = sinCosSeries(true, ssig1, csig1, c2a);
        let c3a = newSeries(order);
        geodesic.c3f(eps, c3a);
        this.c3a = c3a.toList();
        this.a3c = -e.f * salp0 * geodesic.a3f(eps);
        this.b31 = sinCosSeries(true, ssig1, csig1, c3a);
        let c4a = newSeries(order);
        geodesic.c4f(eps, c4a);
        this.c4a = c4a.toList();
        this.a4 = sq(e.a) * calp0 * salp0 * e.e2;
        this.b41 = sinCosSeries(false, ssig1, csig1, c4a);
      }

The point at distance `s12` along the line.

      public position(s12: Float64): GeodesicResult { genPosition(false, s12, false) }

The same, but with `lon2` unrolled: `lon1` plus how far east the line
went, so a line once around the Earth ends 360° on, as polygons need.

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
        let lon2 = if (unroll) { lon1 + lon12 } else { angNormalize(angNormalize(lon1) + angNormalize(lon12)) };
        let lat2 = atan2d(sbet2, f1 * cbet2);
        let azi2 = atan2d(salp2, calp2);
        let b22 = sinCosSeries(true, ssig2, csig2, c2a);
        let ab2 = (1.0 + a2m1) * (b22 - b21);
        let j12 = (a1m1 - a2m1) * sig12 + (ab1 - ab2);
        let m12 = b * ((dn2 * (csig1 * ssig2) - dn1 * (ssig1 * csig2)) - csig1 * csig2 * j12);
        let t = k2 * (ssig2 - ssig1) * (ssig2 + ssig1) / (dn1 + dn2);
        let mm12 = csig12 + (t * ssig2 - csig2 * j12) * ssig1 / dn1;
        let mm21 = csig12 - (t * ssig1 - csig1 * j12) * ssig2 / dn2;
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
        let a12 = if (arcmode) { s12a12 } else { toDegrees(sig12) };
        new GeodesicResult(lat1, angNormalize(lon1), azi1, lat2, lon2, azi2, s12, a12, m12, mm12, mm21, area)
      }
    }
