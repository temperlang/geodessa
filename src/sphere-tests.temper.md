# Sphere tests

    let close(a: Float64, b: Float64, tol: Float64): Boolean {
      (a - b).abs() <= tol
    }

    let r = 6371008.8;
    let earth = new Sphere(r);
    let quarter = r * Float64.pi / 2.0;

    test("haversine distances") {
      assert(close(earth.distance(0.0, 0.0, 0.0, 90.0), quarter, 1.0e-6));
      assert(close(earth.distance(0.0, 0.0, 90.0, 0.0), quarter, 1.0e-6));
      assert(close(earth.distance(0.0, 0.0, 0.0, 180.0), 2.0 * quarter, 1.0e-6));
      assert(close(earth.distance(10.0, 179.5, 10.0, -179.5), earth.distance(10.0, 0.0, 10.0, 1.0), 1.0e-6));
      assert(earth.distance(12.0, 34.0, 12.0, 34.0) == 0.0);
      // Nearly antipodal, `distance` stays accurate, while the
      // haversine formula's arcsine loses about half its digits.
      let nearly = 2.0 * quarter * (179.9999 / 180.0);
      assert(close(earth.distance(0.0, 0.0, 0.0, 179.9999), nearly, 1.0e-6));
      assert(close(earth.haversineDistance(0.0, 0.0, 0.0, 179.9999), nearly, 1.0));
      assert(close(earth.haversineDistance(0.0, 0.0, 0.0, 90.0), quarter, 1.0e-6));
      assert(close(earth.haversineDistance(51.5, -0.12, 40.7, -74.0), earth.distance(51.5, -0.12, 40.7, -74.0), 1.0e-6));
      assert(sphereEarth.radius == 6371008.8);
    }

    test("bearings") {
      assert(close(earth.initialBearing(0.0, 0.0, 0.0, 90.0), 90.0, 1.0e-12));
      assert(close(earth.initialBearing(0.0, 0.0, 10.0, 0.0), 0.0, 1.0e-12));
      assert(close(earth.initialBearing(0.0, 0.0, -10.0, 0.0), 180.0, 1.0e-12));
      assert(close(earth.initialBearing(0.0, 10.0, 0.0, 0.0), 270.0, 1.0e-12));
      // Along a great circle from 45°N heading east, the bearing turns.
      let b1 = earth.initialBearing(45.0, 0.0, 45.0, 90.0);
      let b2 = earth.finalBearing(45.0, 0.0, 45.0, 90.0);
      assert(b1 < 90.0 && b2 > 90.0 && close(b1 + b2, 180.0, 1.0e-12));
    }

    test("destination and midpoint") {
      let d = earth.destination(0.0, 0.0, 90.0, quarter);
      assert(close(d.latitude, 0.0, 1.0e-12) && close(d.longitude, 90.0, 1.0e-12));
      let n = earth.destination(0.0, 20.0, 0.0, quarter);
      assert(close(n.latitude, 90.0, 1.0e-9));
      let w = earth.destination(0.0, 170.0, 90.0, quarter);
      assert(close(w.longitude, -100.0, 1.0e-9));
      let m = earth.midpoint(0.0, 0.0, 0.0, 90.0);
      assert(close(m.latitude, 0.0, 1.0e-12) && close(m.longitude, 45.0, 1.0e-12));
      let p = earth.midpoint(10.0, 179.0, 10.0, -179.0);
      assert(close(p.longitude.abs(), 180.0, 1.0e-9));
      // A destination's distance is what was asked.
      let q = earth.destination(51.5, -0.12, 123.0, 4.0e6);
      assert(close(earth.distance(51.5, -0.12, q.latitude, q.longitude), 4.0e6, 1.0e-6));
    }

    test("cross-track and along-track distances") {
      // The path runs east along the equator; 10°N is to its left.
      let x = earth.crossTrackDistance(0.0, 0.0, 0.0, 90.0, 10.0, 45.0);
      assert(close(x, -r * Float64.pi / 18.0, 1.0e-6));
      let y = earth.crossTrackDistance(0.0, 0.0, 0.0, 90.0, -10.0, 45.0);
      assert(close(y, r * Float64.pi / 18.0, 1.0e-6));
      let a = earth.alongTrackDistance(0.0, 0.0, 0.0, 90.0, 10.0, 45.0);
      assert(close(a, r * Float64.pi / 4.0, 1.0e-6));
    }
