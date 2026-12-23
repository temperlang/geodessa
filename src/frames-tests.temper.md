# Frame tests

    let close(a: Float64, b: Float64, tol: Float64): Boolean {
      (a - b).abs() <= tol
    }

    test("geodetic to ECEF on the axes") {
      let x = wgs84.toEcef(0.0, 0.0, 0.0);
      assert(x.x == 6378137.0 && x.y == 0.0 && x.z == 0.0);
      let y = wgs84.toEcef(0.0, 90.0, 10.0);
      assert(y.x == 0.0 && y.y == 6378147.0 && y.z == 0.0);
      let n = wgs84.toEcef(90.0, 0.0, 0.0);
      assert(n.x == 0.0 && close(n.z, wgs84.b, 1.0e-9));
      let s = wgs84.toEcef(-90.0, 0.0, -100.0);
      assert(close(s.z, -wgs84.b + 100.0, 1.0e-9));
      let p = wgs84.toEcef(45.0, 45.0, 1000.0);
      assert(close(p.x, 3194919.1450605746, 1.0e-8));
      assert(close(p.y, 3194919.1450605746, 1.0e-8));
      assert(close(p.z, 4488055.515647106, 1.0e-8));
    }

The reverse conversion, checked by the forward one, which is a closed
formula: every point of a grid of latitudes, longitudes, and heights
from 5 km below the surface to beyond geostationary orbit must come
back within 1e-12° (0.1 µm on the Earth) and 10 nm in height, or a
part in 10¹⁵ of its distance from the center far out.

    let roundTrips(e: Ellipsoid): Boolean {
      let heights = [-5000.0, 0.0, 8848.86, 4.0e5, 3.6e7];
      var ok = true;
      for (var i = -12; i <= 12; i += 1) {
        let lat = i.toFloat64() * 7.5;
        for (var j = -4; j <= 4; j += 1) {
          let lon = j.toFloat64() * 44.9;
          for (let h of heights) {
            let c = e.toEcef(lat, lon, h);
            let g = e.fromEcef(c.x, c.y, c.z);
            let r = hypot(hypot(c.x, c.y), c.z);
            let latOk = close(g.latitude, lat, 1.0e-12);
            let lonOk = lat.abs() == 90.0 || close(g.longitude, lon, 1.0e-12);
            let hOk = close(g.height, h, 1.0e-8.max(r * 1.0e-15));
            if (!(latOk && lonOk && hOk)) {
              console.log("round trip ${lat.toString()} ${lon.toString()} ${h.toString()}: ${g.latitude.toString()} ${g.longitude.toString()} ${g.height.toString()}");
              ok = false;
            }
          }
        }
      }
      ok
    }

    test("ECEF round trips on Earth, Mars, the Moon, and prolate") {
      assert(roundTrips(wgs84));
      assert(roundTrips(iauMars));
      assert(roundTrips(iauMoon));
      assert(roundTrips(iauJupiter));
      assert(roundTrips(Ellipsoid.fromFlattening(6.4e6, -1.0 / 150.0) orelse panic()));
    }

    test("ECEF to geodetic at the center and on the equatorial plane") {
      let c = wgs84.fromEcef(0.0, 0.0, 0.0);
      assert(c.latitude == 90.0 && close(c.height, -wgs84.b, 1.0e-6));
      // Deep inside, near the center, the answer is one of several
      // nearest surface points, but it must give back the same point.
      for (let p of [[1000.0, 0.0, 0.0], [0.0, 2000.0, -10.0], [30000.0, 100.0, 5.0]]) {
        let g = wgs84.fromEcef(p[0], p[1], p[2]);
        let b = wgs84.toEcef(g.latitude, g.longitude, g.height);
        assert(close(b.x, p[0], 1.0e-6) && close(b.y, p[1], 1.0e-6) && close(b.z, p[2], 1.0e-6));
      }
      let g = wgs84.fromEcef(6378137.0, 0.0, 0.0);
      assert(g.latitude == 0.0 && g.longitude == 0.0 && close(g.height, 0.0, 1.0e-9));
    }

    test("ENU, NED, and AER") {
      let frame = wgs84.localFrame(45.0, 7.0, 300.0);
      // Straight up.
      let up = frame.toEnu(45.0, 7.0, 1300.0);
      assert(close(up.east, 0.0, 1.0e-8) && close(up.north, 0.0, 1.0e-8) && close(up.up, 1000.0, 1.0e-8));
      let aer = frame.toAer(45.0, 7.0, 1300.0);
      assert(close(aer.elevation, 90.0, 1.0e-9) && close(aer.range, 1000.0, 1.0e-8));
      // A point to the north is at azimuth 0, below the horizon.
      let north = frame.toAer(45.01, 7.0, 300.0);
      assert(angDiff(north.azimuth, 0.0).s.abs() < 1.0e-9 && north.elevation < 0.0);
      let east = frame.toAer(45.0, 7.01, 300.0);
      assert(close(east.azimuth, 90.0, 0.01));
      let west = frame.toAer(45.0, 6.99, 300.0);
      assert(close(west.azimuth, 270.0, 0.01));
      // NED is ENU's axes swapped, with down for up.
      let ned = frame.toNed(45.1, 7.2, 900.0);
      let enu = frame.toEnu(45.1, 7.2, 900.0);
      assert(ned.north == enu.north && ned.east == enu.east && ned.down == -enu.up);
      // And back.
      let g = frame.fromEnu(enu.east, enu.north, enu.up);
      assert(close(g.latitude, 45.1, 1.0e-12) && close(g.longitude, 7.2, 1.0e-12) && close(g.height, 900.0, 1.0e-8));
      let g2 = frame.fromNed(ned.north, ned.east, ned.down);
      assert(close(g2.latitude, 45.1, 1.0e-12) && close(g2.height, 900.0, 1.0e-8));
      let a = frame.toAer(45.1, 7.2, 900.0);
      let g3 = frame.fromAer(a.azimuth, a.elevation, a.range);
      assert(close(g3.latitude, 45.1, 1.0e-12) && close(g3.longitude, 7.2, 1.0e-12) && close(g3.height, 900.0, 1.0e-8));
    }

    test("a local frame at the pole") {
      let frame = wgs84.localFrame(90.0, 0.0, 0.0);
      // From the north pole, every direction is south; longitude 0 lies
      // at azimuth 180 in the frame of longitude 0.
      let a = frame.toAer(89.0, 0.0, 0.0);
      assert(close(a.azimuth, 180.0, 1.0e-9));
      let b = frame.toAer(89.0, 90.0, 0.0);
      assert(close(b.azimuth, 90.0, 1.0e-9));
    }
