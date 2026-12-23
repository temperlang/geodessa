# Geodesic tests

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
      [35.60777, -139.44815, 111.09874842956033, -11.17491, -69.95921, 129.28927088970877, 8935244.56048183, 80.50729714281974, 6273170.205530384, 0.16606318447386068, 0.16479116945612937, 12841384694976.432],
      [55.52454, 106.05087, 22.0200598809828, 77.03196, 197.18234, 109.11204111067151, 4105086.171392441, 36.89274069044589, 3828869.3344387608, 0.8007634960809261, 0.8010100698420101, 61674961290615.62],
      [-21.97856, 142.59065, -32.44456876433189, 41.84138, 98.56635, -41.84359951440466, 8394328.894657671, 75.62930491011522, 6161154.577311061, 0.2481633923395038, 0.24930251203627893, -6637997720646.717],
      [-66.99028, 112.2363, 173.73491240878403, -12.70631, 285.90344, 2.512956620913668, 11150344.231208025, 100.27863418115575, 6289939.567044669, -0.17199490274700385, -0.17722569526345708, -121287239862139.75],
      [-17.42761, 173.34268, -159.03355766119293, -15.84784, 5.93557, -20.78748465153699, 16076603.163118068, 144.64010881028625, 3732902.1583877187, -0.8127363870007047, -0.8129980051915447, 97825992354058.7],
      [32.84994, 48.28919, 150.492927788122, -56.28556, 202.29132, 48.11344939981676, 16727068.943816446, 150.5657999854666, 3147838.191018094, -0.8733491808692313, -0.8650503676711063, -72445258525585.02],
      [6.96833, 52.74123, 92.58158538631771, -7.39675, 206.17291, 90.72169216592391, 17102477.249695837, 154.14736623911355, 2772035.616991758, -0.8999128252030245, -0.8998689217711074, -1311796973197.995],
      [-50.56724, -16.30485, -105.43967990759016, -33.56571, -94.97412, -47.34854783565033, 6455670.511866869, 58.083719495371255, 5409150.7979815835, 0.5305350803599727, 0.529887226444366, 41071447902810.05],
      [-58.93002, -8.90775, 140.96539790250068, -8.91104, 133.13503, 19.255429433416598, 11756066.021986462, 105.75569124140688, 6151101.227070854, -0.26548622269867184, -0.2706848387451074, -86143460552774.73],
      [-68.82867, -74.28391, 93.77434776311487, -50.63005, -8.36685, 34.65564085411343, 3956936.926063544, 35.572254987389286, 3708890.9544062656, 0.8144396373638351, 0.8142085981535834, -41845309450093.79],
      [-10.62672, -32.0898, -86.42671328674776, 5.883, -134.31681, -80.47378097103487, 11470869.386456301, 103.38739563450406, 6184411.662265971, -0.23138683500430238, -0.2315509762228679, 4198803992123.548],
      [-21.76221, 166.90563, 29.31942120693643, 48.72884, 213.97627, 43.50867194641017, 9098627.398655491, 81.96347671612196, 6299240.916699228, 0.13965943368590333, 0.14152969707656796, 10024709850277.477],
      [-19.79938, -174.47484, 71.16727578017154, -11.99349, -154.35109, 65.58909977519923, 2319004.860116939, 20.896611684802387, 2267960.8703918327, 0.9342700186712585, 0.9342488713503279, -3935477535005.785],
      [-11.95887, -116.94513, 92.71261983045255, 4.57352, 7.16501, 78.64960934409585, 13834722.580140138, 124.68868416108977, 5228093.177931598, -0.5687935675566647, -0.5691873195239722, -9919582785894.854],
      [-87.85331, 85.66836, -65.12031304024275, 66.48646, 16.09921, -4.888658719272296, 17286615.314714465, 155.58592449699137, 2635887.472911018, -0.9069797577139858, -0.9109560888304277, 42667211366919.53],
      [1.74708, 128.32011, -101.58484363117385, -11.16617, 11.87109, -86.32579329643748, 12942901.124134742, 116.65051248430186, 5682744.841327057, -0.44857868222697644, -0.4482449034000773, 10763055294345.652],
      [-25.72959, -144.90758, -153.6474686931172, -57.70581, -269.17879, -48.34398315887649, 9413446.745245311, 84.6645338384043, 6356176.689888128, 0.09492245755254702, 0.09737058264766572, 74515122850712.44],
      [-41.22777, 122.32875, 14.285113402275739, -7.57291, 130.37946, 10.805303085187369, 3812686.035106021, 34.34330804743883, 3588703.8812128855, 0.8260522259321789, 0.825721582009202, -2456961531057.857],
      [11.01307, 138.25278, 79.43682622782374, 6.62726, 247.05981, 103.70809021552266, 11911190.819018409, 107.34166995411458, 6070904.722786735, -0.297676089236574, -0.2978514339025232, 17121631423099.695],
      [-29.47124, 95.14681, -163.77913044168838, -27.46601, -69.15955, -15.90933594555497, 13487015.838114548, 121.29402671574228, 5481428.994573639, -0.5152722554537326, -0.5155658796472179, 104679964020340.31]
    ];

    test("inverse, all outputs") {
      for (let c of cases) {
        let r = geod.inverse(c[0], c[1], c[3], c[4]);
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
        let r = geod.direct(c[0], c[1], c[2], c[6]);
        assert(close(r.lat2, c[3], 1.0e-13));
        assert(lonClose(r.lon2, c[4], 1.0e-13));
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
        let r = geod.line(c[0], c[1], c[2]).arcPosition(c[7]);
        assert(close(r.lat2, c[3], 1.0e-13));
        assert(lonClose(r.lon2, c[4], 1.0e-13));
        assert(close(r.s12, c[6], 1.0e-8));
      }
    }

    test("GeodSolve0, 1: JFK to CDG") {
      let r = geod.inverse(40.6, -73.8, 49.01666667, 2.55);
      assert(close(r.azi1, 53.47022, 0.5e-5) && close(r.azi2, 111.59367, 0.5e-5));
      assert(close(r.s12, 5853226.0, 0.5));
      let d = geod.direct(40.63972222, -73.77888889, 53.5, 5850.0e3);
      assert(close(d.lat2, 49.01467, 0.5e-5) && close(d.lon2, 2.56106, 0.5e-5));
      assert(close(d.azi2, 111.62947, 0.5e-5));
    }

    test("GeodSolve2: prolate, nearly antipodal") {
      let r = prolate.inverse(0.07476, 0.0, -0.07476, 180.0);
      assert(close(r.azi1, 90.00078, 0.5e-5) && close(r.azi2, 90.00078, 0.5e-5));
      assert(close(r.s12, 20106193.0, 0.5));
      let s = prolate.inverse(0.1, 0.0, -0.1, 180.0);
      assert(close(s.azi1, 90.00105, 0.5e-5) && close(s.s12, 20106193.0, 0.5));
    }

    test("GeodSolve4: tiny distance") {
      let r = geod.inverse(36.493349428792, 0.0, 36.49334942879201, 0.0000008);
      assert(close(r.s12, 0.072, 0.5e-3));
    }

    test("GeodSolve5: through the pole") {
      let d = geod.direct(0.01777745589997, 30.0, 0.0, 10.0e6);
      assert(close(d.lat2, 90.0, 0.5e-5));
      if (d.lon2 < 0.0) {
        assert(close(d.lon2, -150.0, 0.5e-5) && close(d.azi2.abs(), 180.0, 0.5e-5));
      } else {
        assert(close(d.lon2, 30.0, 0.5e-5) && close(d.azi2, 0.0, 0.5e-5));
      }
    }

    test("GeodSolve6, 9, 10, 11: nearly antipodal") {
      assert(close(geod.inverse(88.202499451857, 0.0, -88.202499451857, 179.981022032992859592).s12, 20003898.214, 0.5e-3));
      assert(close(geod.inverse(89.262080389218, 0.0, -89.262080389218, 179.992207982775375662).s12, 20003925.854, 0.5e-3));
      assert(close(geod.inverse(89.333123580033, 0.0, -89.333123580032997687, 179.99295812360148422).s12, 20003926.881, 0.5e-3));
      assert(close(geod.inverse(56.320923501171, 0.0, -56.320923501171, 179.664747671772880215).s12, 19993558.287, 0.5e-3));
      assert(close(geod.inverse(52.784459512564, 0.0, -52.784459512563990912, 179.634407464943777557).s12, 19991596.095, 0.5e-3));
      assert(close(geod.inverse(48.522876735459, 0.0, -48.52287673545898293, 179.599720456223079643).s12, 19989144.774, 0.5e-3));
    }

    test("GeodSolve12: a very prolate ellipsoid") {
      let g = (Ellipsoid.fromFlattening(89.8, -1.83) orelse panic()).geodesic();
      let r = g.inverse(0.0, 0.0, -10.0, 160.0);
      assert(close(r.azi1, 120.27, 1.0e-2) && close(r.azi2, 105.15, 1.0e-2));
      assert(close(r.s12, 266.7, 1.0e-1));
    }

    test("GeodSolve14, 55: NaN in, NaN out") {
      let r = geod.inverse(0.0, 0.0, 1.0, NaN);
      assert(isNan(r.azi1) && isNan(r.azi2) && isNan(r.s12));
      let s = geod.inverse(NaN, 0.0, 0.0, 90.0);
      assert(isNan(s.azi1) && isNan(s.azi2) && isNan(s.s12));
      let t = geod.inverse(NaN, 0.0, 90.0, 9.0);
      assert(isNan(t.azi1) && isNan(t.s12));
    }

    test("GeodSolve15, 26: areas on prolate and sphere") {
      assert(close(prolate.direct(1.0, 2.0, 3.0, 4.0).area12, 23700.0, 0.5));
      let sphere = (Ellipsoid.sphere(6.4e6) orelse panic()).geodesic();
      assert(close(sphere.inverse(1.0, 2.0, 3.0, 4.0).area12, 49911046115.0, 0.5));
    }

    test("GeodSolve17, 29: longitudes are normalized") {
      let d = geod.direct(40.0, -75.0, -10.0, 2.0e7);
      assert(close(d.lat2, -39.0, 1.0) && close(d.lon2, 105.0, 1.0) && close(d.azi2, -170.0, 1.0));
      let p = geod.line(40.0, -75.0, -10.0).position(2.0e7);
      assert(close(p.lon2, 105.0, 1.0));
      let r = geod.inverse(0.0, 539.0, 0.0, 181.0);
      assert(close(r.lon1, 179.0, 1.0e-10) && close(r.lon2, -179.0, 1.0e-10));
      assert(close(r.s12, 222639.0, 0.5));
    }

    test("GeodSolve28: f = 0.1") {
      let g = (Ellipsoid.fromFlattening(6.4e6, 0.1) orelse panic()).geodesic();
      assert(close(g.direct(1.0, 2.0, 10.0, 5.0e6).a12, 48.55570690, 0.5e-8));
    }

    test("GeodSolve33: along the equator") {
      let a = geod.inverse(0.0, 0.0, 0.0, 179.0);
      assert(close(a.azi1, 90.0, 0.5e-5) && close(a.azi2, 90.0, 0.5e-5) && close(a.s12, 19926189.0, 0.5));
      let b = geod.inverse(0.0, 0.0, 0.0, 179.5);
      assert(close(b.azi1, 55.96650, 0.5e-5) && close(b.azi2, 124.03350, 0.5e-5) && close(b.s12, 19980862.0, 0.5));
      let c = geod.inverse(0.0, 0.0, 0.0, 180.0);
      assert(close(c.azi1, 0.0, 0.5e-5) && close(c.azi2.abs(), 180.0, 0.5e-5) && close(c.s12, 20003931.0, 0.5));
      let d = geod.inverse(0.0, 0.0, 1.0, 180.0);
      assert(close(d.azi1, 0.0, 0.5e-5) && close(d.s12, 19893357.0, 0.5));
      let s = (Ellipsoid.sphere(6.4e6) orelse panic()).geodesic();
      assert(close(s.inverse(0.0, 0.0, 0.0, 179.0).s12, 19994492.0, 0.5));
      let e = s.inverse(0.0, 0.0, 0.0, 180.0);
      assert(close(e.azi1, 0.0, 0.5e-5) && close(e.s12, 20106193.0, 0.5));
      let p = (Ellipsoid.fromFlattening(6.4e6, -1.0 / 300.0) orelse panic()).geodesic();
      let f = p.inverse(0.0, 0.0, 0.0, 180.0);
      assert(close(f.azi1, 90.0, 0.5e-5) && close(f.s12, 20106193.0, 0.5));
      let g = p.inverse(0.0, 0.0, 0.5, 180.0);
      assert(close(g.azi1, 33.02493, 0.5e-5) && close(g.azi2, 146.97364, 0.5e-5) && close(g.s12, 20082617.0, 0.5));
      let h = p.inverse(0.0, 0.0, 1.0, 180.0);
      assert(close(h.azi1, 0.0, 0.5e-5) && close(h.s12, 20027270.0, 0.5));
    }

    test("GeodSolve59: nearly antipodal, tight") {
      let r = geod.inverse(5.0, 0.00000000000001, 10.0, 180.0);
      assert(close(r.azi1, 0.000000000000035, 1.5e-14));
      assert(close(r.azi2, 179.99999999999996, 1.5e-14));
      assert(close(r.s12, 18345191.174332713, 5.0e-9));
    }

    test("GeodSolve61, 66: lines from inverse") {
      let d = geod.direct(45.0, 0.0, -0.000000000000000003, 1.0e7);
      assert(close(d.lat2, 45.30632, 0.5e-5) && close(d.lon2.abs(), 180.0, 0.5e-5) && close(d.azi2.abs(), 180.0, 0.5e-5));
      let line = geod.inverseLine(-5.0, -0.000000000000002, -10.0, 180.0);
      let p = line.position(2.0e7);
      assert(close(p.lat2, 4.96445, 0.5e-5) && close(p.lon2.abs(), 180.0, 0.5e-5) && close(p.azi2, 0.0, 0.5e-5));
      let q = line.position(0.5 * line.distance);
      assert(close(q.lat2, -87.52461, 0.5e-5) && close(q.lon2, 0.0, 0.5e-5) && close(q.azi2.abs(), 180.0, 0.5e-5));
    }

    test("GeodSolve65: area along an inverse line") {
      let line = geod.inverseLine(30.0, -0.000000000000000001, -31.0, 180.0);
      let p = line.position(1.0e7);
      assert(close(p.lat2, -60.23169, 0.5e-5) && close(p.a12, 90.06544, 0.5e-5));
      assert(close(p.m12, 6363636.0, 0.5) && close(p.scale21, 0.0013749, 0.5e-7) && close(p.area12, 0.0, 0.5));
      let q = line.position(2.0e7);
      assert(close(q.lat2, -30.03547, 0.5e-5) && close(q.a12, 179.96459, 0.5e-5));
      assert(close(q.m12, 54342.0, 0.5) && close(q.scale21, -0.9954339, 0.5e-7));
      assert(close(q.area12, 127516405431022.0, 0.5));
    }

    test("GeodSolve71, 73: positions and the sign of zero") {
      let line = geod.line(1.0, 2.0, 45.0);
      let p = line.position(0.5e7);
      assert(close(p.lat2, 30.92625, 0.5e-5) && close(p.lon2, 37.54640, 0.5e-5) && close(p.azi2, 55.43104, 0.5e-5));
      let d = geod.direct(90.0, 10.0, 180.0, -1.0e6);
      assert(close(d.lat2, 81.04623, 0.5e-5) && close(d.lon2, -170.0, 0.5e-5));
      assert(close(d.azi2, 0.0, 0.5e-5) && !signBit(d.azi2));
    }

    test("GeodSolve74, 76, 78: short, and where Vincenty fails") {
      let r = geod.inverse(54.1589, 15.3872, 54.1591, 15.3877);
      assert(close(r.azi1, 55.723110355, 5.0e-9) && close(r.azi2, 55.723515675, 5.0e-9));
      assert(close(r.s12, 39.527686385, 5.0e-9) && close(r.a12, 0.000355495, 5.0e-9));
      assert(close(r.m12, 39.527686385, 5.0e-9) && close(r.scale12, 0.999999995, 5.0e-9));
      assert(close(r.area12, 286698586.30197, 5.0e-4));
      // Vincenty's method doesn't converge for this pair.
      let v = geod.inverse(-(41.0 + 19.0 / 60.0), 174.0 + 49.0 / 60.0, 40.0 + 58.0 / 60.0, -(5.0 + 30.0 / 60.0));
      assert(close(v.azi1, 160.39137649664, 0.5e-11) && close(v.azi2, 19.50042925176, 0.5e-11));
      assert(close(v.s12, 19960543.857179, 0.5e-6));
      let w = geod.inverse(27.2, 0.0, -27.1, 179.5);
      assert(close(w.azi1, 45.82468716758, 0.5e-11) && close(w.azi2, 134.22776532670, 0.5e-11));
      assert(close(w.s12, 19974354.765767, 0.5e-6));
    }

    test("waypoints") {
      let points = geod.waypoints(40.6, -73.8, 49.01666667, 2.55, 5);
      assert(points.length == 5);
      assert(points[0].latitude == 40.6 && points[0].longitude == -73.8);
      assert(points[4].latitude == 49.01666667 && points[4].longitude == 2.55);
      let total = geod.inverse(40.6, -73.8, 49.01666667, 2.55).s12;
      for (var i = 1; i < 5; i += 1) {
        let s = geod.inverse(40.6, -73.8, points[i].latitude, points[i].longitude).s12;
        assert(close(s, total * i.toFloat64() / 4.0, 1.0e-6));
      }
    }

Haversine on the mean-radius sphere against the geodesic: the gap the
sphere functions' docs warn about, up to about 0.56%.

    test("haversine versus Karney") {
      let k = geod.inverse(0.0, 0.0, 0.0, 90.0).s12;
      let h = sphereEarth.distance(0.0, 0.0, 0.0, 90.0);
      assert((h - k).abs() / k < 0.0012);
      // North-south at the equator, where the meridian curves least.
      let k2 = geod.inverse(0.0, 0.0, 1.0, 0.0).s12;
      let h2 = sphereEarth.distance(0.0, 0.0, 1.0, 0.0);
      assert((h2 - k2) / k2 > 0.005 && (h2 - k2) / k2 < 0.006);
    }

## Other bodies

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

    let chord(e: Ellipsoid, lat1: Float64, lon1: Float64, lat2: Float64, lon2: Float64): Float64 {
      let p = e.toEcef(lat1, lon1, 0.0);
      let q = e.toEcef(lat2, lon2, 0.0);
      hypot(hypot(p.x - q.x, p.y - q.y), p.z - q.z)
    }

    let bodyErrors(body: BodyCases): List<Float64> {
      let g = body.ellipsoid.geodesic();
      var direct = 0.0;
      var inverse = 0.0;
      for (let c of body.cases) {
        let d = g.direct(c[0], 0.0, c[1], c[2]);
        direct = direct.max(chord(body.ellipsoid, d.lat2, d.lon2, c[3], c[4]));
        let i = g.inverse(c[0], 0.0, c[3], c[4]);
        // Never longer than the reference path, which may not be the
        // shortest once it passes its conjugate point.
        let longer = i.s12 - c[2];
        let s12Error = if (longer > -1.0e-3 * c[2]) { longer.abs() } else { 0.0 };
        // And the inverse's own geodesic must reach point 2.
        let back = g.direct(c[0], 0.0, i.azi1, i.s12);
        let miss = chord(body.ellipsoid, back.lat2, back.lon2, c[3], c[4]);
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
