# Geohash: Redis's 52-bit form

Redis's geo commands keep each point as a sorted-set score: a geohash
of 26 longitude and 26 latitude bits interleaved, longitude first, as a
52-bit integer. Two things differ from [standard
geohashes](geohash.temper.md). Latitudes run from -85.05112878 to
85.05112878, Web Mercator's limits, not -90 to 90, so the letters of a
score aren't a geohash. And each axis's bits come from Redis's own
arithmetic, `(x - min) / (max - min) * 2^26`, truncated, not bisection,
so a point within a rounding error of a cell edge lands where Redis
puts it. Every step is exact in Float64 and Int64 on every backend.

    export let geohashRedisMaxLatitude = 85.05112878;

    let redisCells = 67108864.0; // 2^26, the cells along each axis
    let redisScores = 4503599627370496i64; // 2^52

## Scores

GEOADD's score for a point, or an `InvalidGeohash` for a latitude
beyond Redis's limits or a longitude that isn't finite. Longitudes
wrap, as `geohashEncode`'s do, where GEOADD would refuse those beyond
±180. The top edges, latitude 85.05112878 and longitude 180, go in the
last cell. Redis's own arithmetic carries them into a 27th bit, giving
a score past 2^52 (6755399441055744 for latitude 85.05112878 at
longitude 0), outside its own searches' ranges; `geohashRedisDecode`
refuses those scores.

    export let geohashRedisEncode(point: LatLon): Int64 throws GeodessaError {
      let lat = point.lat;
      if (isNan(lat) || lat.abs() > geohashRedisMaxLatitude) {
        throw new InvalidGeohash("latitude outside Redis's limits, ±85.05112878");
      }
      if (!isFinite(point.lon)) { throw new InvalidGeohash("longitude not finite"); }
      let latBits = redisOffset(lat, geohashRedisMaxLatitude);
      let lonBits = redisOffset(angNormalize(point.lon), 180.0);
      // The high 26 bits, then the low 26, each from 13 bits an axis.
      let high = interleaved(lonBits >> 13, latBits >> 13);
      let low = interleaved(lonBits & 8191, latBits & 8191);
      high.toInt64() * 67108864i64 + low.toInt64()
    }

An axis's 26 bits, on [-max, max].

    let redisOffset(x: Float64, max: Float64): Int {
      ((x + max) / (max + max) * redisCells).toInt32Unsafe().min(67108863)
    }

The 13 bits of each, longitude's first, as 26.

    let interleaved(lon: Int, lat: Int): Int {
      var bits = 0;
      for (var b = 12; b >= 0; b -= 1) {
        bits = bits * 4 + ((lon >> b) & 1) * 2 + ((lat >> b) & 1);
      }
      bits
    }

The cell a score names, as Redis decodes it; its `center` is what
GEOPOS gives. An `InvalidGeohash` for a score outside [0, 2^52).

    export let geohashRedisDecode(score: Int64): LatLonBounds throws GeodessaError {
      if (score < 0i64 || score >= redisScores) {
        throw new InvalidGeohash("Redis geohash score outside [0, 2^52)");
      }
      // Each half, 26 bits, fits an Int.
      let high = (score / 67108864i64).toInt32Unsafe();
      let low = (score % 67108864i64).toInt32Unsafe();
      var lon = 0;
      var lat = 0;
      for (var b = 25; b >= 0; b -= 2) {
        lon = lon * 2 + ((high >> b) & 1);
        lat = lat * 2 + ((high >> (b - 1)) & 1);
      }
      for (var b = 25; b >= 0; b -= 2) {
        lon = lon * 2 + ((low >> b) & 1);
        lat = lat * 2 + ((low >> (b - 1)) & 1);
      }
      let m = geohashRedisMaxLatitude;
      new LatLonBounds(
        new LatLon(redisEdge(lat, m), redisEdge(lon, 180.0)),
        new LatLon(redisEdge(lat + 1, m), redisEdge(lon + 1, 180.0)),
      )
    }

A cell edge, `min + i / 2^26 * (max - min)`, in Redis's order.

    let redisEdge(i: Int, max: Float64): Float64 {
      -max + i.toFloat64() / redisCells * (max + max)
    }

## Strings

GEOHASH's string for a score: the cell's center, encoded again as a
standard geohash (latitudes on [-90, 90]) by Redis's arithmetic, its
first ten letters, and a `0`, since 52 bits fill only ten and a bit.

    export let geohashRedisToString(score: Int64): String throws GeodessaError {
      let c = (try geohashRedisDecode(score)).center;
      let lonBits = redisOffset(c.lon, 180.0);
      let latBits = redisOffset(c.lat, 90.0);
      let out = new StringBuilder();
      var letter = 0;
      var n = 0;
      for (var b = 25; b >= 1; b -= 1) {
        letter = letter * 4 + ((lonBits >> b) & 1) * 2 + ((latBits >> b) & 1);
        n += 2;
        if (n >= 5) {
          // Five bits make a letter; the sixth, if any, starts the next.
          n -= 5;
          out.append(geohashLetters[letter >> n]);
          letter = letter & ((1 << n) - 1);
        }
      }
      out.append("0");
      out.toString()
    }

The score for a geohash string: of its cell's center, as for
`geohashRedisEncode`. Only the first ten letters count, the 50 bits
GEOHASH's strings carry, so a string from `geohashRedisToString` comes
back to one with the same string, if not always the same score (Redis's
cells are finer in latitude). An `InvalidGeohash` for a bad letter, as
`geohashDecode` gives, or a center beyond Redis's limits.

    export let geohashRedisFromString(hash: String): Int64 throws GeodessaError {
      try geohashDecode(hash);
      var end = String.begin;
      for (var k = 0; k < 10 && hash.hasIndex(end); k += 1) { end = hash.next(end); }
      try geohashRedisEncode((try geohashDecode(hash.slice(String.begin, end))).center)
    }

## Tests

Redis's documented examples, Redis's own results for the points in
its tests, then the [generated cases](geohash-redis-cases.temper.md)
from an independent implementation of Redis's arithmetic, which must
match exactly.

    class GeohashRedisCase(
      public lat: Float64,
      public lon: Float64,
      public score: Int64,
      public south: Float64,
      public west: Float64,
      public north: Float64,
      public east: Float64,
      public text: String,
      public back: Int64,
    ) {}

    let redisScore(lat: Float64, lon: Float64): Int64 {
      geohashRedisEncode(new LatLon(lat, lon)) orelse panic()
    }

    test("Redis's documented examples") {
      // The GEOADD, GEOPOS, and GEOHASH pages' Sicily: Palermo and
      // Catania's scores, positions, and strings, as Redis's own code
      // gives them.
      let palermo = redisScore(38.115556, 13.361389);
      let catania = redisScore(37.502669, 15.087269);
      assert(palermo == 3479099956230698i64) { palermo.toString() }
      assert(catania == 3479447370796909i64) { catania.toString() }
      let p = (geohashRedisDecode(palermo) orelse panic()).center;
      let c = (geohashRedisDecode(catania) orelse panic()).center;
      assert(near(p.lon, 13.36138933897018433, 1.0e-14) && near(p.lat, 38.11555639549629859, 1.0e-14));
      assert(near(c.lon, 15.08726745843887329, 1.0e-14) && near(c.lat, 37.50266842333162032, 1.0e-14));
      assert((geohashRedisToString(palermo) orelse panic()) == "sqc8b49rny0");
      assert((geohashRedisToString(catania) orelse panic()) == "sqdtr74hyu0");
    }

    class RedisRun(
      public lat: Float64,
      public lon: Float64,
      public score: Int64,
      public posLat: Float64,
      public posLon: Float64,
      public text: String,
    ) {}

    test("Redis's own results for its tests' points") {
      // The points GEOADD'ed in Redis 7.2.0's tests/unit/geo.tcl, with
      // the GEOADD score, GEOPOS position, and GEOHASH string that
      // Redis's geohash.c gives them, compiled and run (BSD-3-Clause;
      // see NOTICE). The first string is also the test's own.
      let runs = [
        new RedisRun(42.6, -5.6, 2157242200379188i64, 42.60000027892573, -5.599999129772186, "ezs42e44yx0"),
        new RedisRun(20.0, 10.0, 3403951602136190i64, 20.000000589104864, 10.000002086162567, "s5x1g8cu2y0"),
        new RedisRun(40.0, 30.0, 3508689552503666i64, 39.99999991084916, 30.00000089406967, "sxj7d9v2fs0"),
        new RedisRun(40.747533, -73.9454966, 1791875804419201i64, 40.74753227099793, -73.94549578428268, "dr5rv3fe940"),
        new RedisRun(40.7648057, -73.9733487, 1791875761332224i64, 40.76480639569882, -73.97334784269333, "dr5rutn20n0"),
        new RedisRun(40.7362513, -73.9903085, 1791875485187452i64, 40.73625022711771, -73.99031013250351, "dr5rsrccug0"),
        new RedisRun(40.7126674, -74.0131604, 1791873972053020i64, 40.712667181451216, -74.0131625533104, "dr5reg922r0"),
        new RedisRun(40.6428986, -73.7858139, 1791895905559723i64, 40.64289898154042, -73.78581315279007, "dr5x0yyf1c0"),
        new RedisRun(40.7498929, -73.9375699, 1791875830079666i64, 40.74989209639727, -73.93757253885269, "dr5rvd233d0"),
        new RedisRun(40.7480973, -73.9564142, 1791875796750882i64, 40.748097513816454, -73.9564123749733, "dr5rv1fwfe0"),
        new RedisRun(-54.53450419804768, -47.27161377668381, 685647598953376i64, -54.53450419804768, -47.27161377668381, "4yq3u23c7x0"),
        new RedisRun(85.0, -0.15307903289794922, 2251798857483664i64, 84.99999965213439, -0.15307635068893433, "gzpgs9b8ch0"),
        new RedisRun(85.00019260486917, 0.3515625, 3753008005464064i64, 85.00019229094251, 0.3515651822090149, "up0781b4000"),
        new RedisRun(85.0, -4.952119588851929, 2251077949042584i64, 84.99999965213439, -4.952116906642914, "gzh7x3cbzk0"),
        new RedisRun(85.0511, 11.25, 3761795782497552i64, 85.05109963070666, 11.250002682209015, "ur05b504840"),
        new RedisRun(65.50900022111811, -45.0, 2181723417036033i64, 65.50900022111811, -44.999997317790985, "g58h8j81840"),
        new RedisRun(85.0511, 90.0, 4315949642896656i64, 85.05109963070666, 90.00000268220901, "yp05b504840"),
        new RedisRun(65.0, 45.0, 3870371397046292i64, 65.00000033039011, 45.000002682209015, "v581b0bh2n0"),
        new RedisRun(85.05, -135.0, 1641937364062212i64, 85.04999956172351, -134.99999731779099, "cp05b4bh0j0"),
        new RedisRun(38.788135, 12.758489, 3479273021651468i64, 38.78813451624225, 12.75848776102066, "sqchdm4mq20"),
        new RedisRun(38.788135, 17.24151, 3481342659049484i64, 38.78813451624225, 17.241510450839996, "squk8m4vk20"),
        new RedisRun(36.0, 179.5, 4217626865679811i64, 35.99999953955607, 179.50000137090683, "xyrsu9egjn0"),
        new RedisRun(36.0, -179.5, 1215245657118569i64, 35.99999953955607, -179.50000137090683, "8n2kg3s54y0"),
        new RedisRun(37.7943, -122.407107, 1367860682352358i64, 37.79430076631936, -122.40710645914078, "9q8zn81zg80"),
        new RedisRun(37.7943, -122.227336, 1367953026114662i64, 37.79430076631936, -122.22733408212662, "9q9p48hzb80"),
      ];
      for (let r of runs) {
        let score = redisScore(r.lat, r.lon);
        assert(score == r.score) { "${r.lat.toString()}, ${r.lon.toString()}: ${score.toString()}" }
        let p = (geohashRedisDecode(score) orelse panic()).center;
        assert(p.lat == r.posLat && p.lon == r.posLon) { score.toString() }
        let text = geohashRedisToString(score) orelse panic();
        assert(text == r.text) { "${score.toString()}: ${text} != ${r.text}" }
      }
    }

    test("generated Redis cases: scores, cells, strings") {
      for (let k of geohashRedisCases) {
        let score = redisScore(k.lat, k.lon);
        assert(score == k.score) { "${k.lat.toString()}, ${k.lon.toString()}: ${score.toString()}" }
        let b = geohashRedisDecode(score) orelse panic();
        assert(b.south == k.south && b.west == k.west && b.north == k.north && b.east == k.east) { score.toString() }
        let text = geohashRedisToString(score) orelse panic();
        assert(text == k.text) { "${score.toString()}: ${text} != ${k.text}" }
        let back = geohashRedisFromString(text) orelse panic();
        assert(back == k.back) { "${text}: ${back.toString()} != ${k.back.toString()}" }
        assert((geohashRedisToString(back) orelse panic()) == text) { text }
      }
    }

    test("Redis limits, wrapping, and errors") {
      // The edges are in, the top ones in the last cell; beyond is out.
      assert(redisScore(geohashRedisMaxLatitude, 180.0) == 4503599627370495i64);
      assert(redisScore(-geohashRedisMaxLatitude, -180.0) == 0i64);
      var message = do { geohashRedisEncode(new LatLon(85.06, 0.0)); "ok" } catch (e) { e.message };
      assert(message == "latitude outside Redis's limits, ±85.05112878") { message }
      message = do { geohashRedisEncode(new LatLon(NaN, 0.0)); "ok" } catch (e) { e.message };
      assert(message == "latitude outside Redis's limits, ±85.05112878") { message }
      message = do { geohashRedisEncode(new LatLon(0.0, Infinity)); "ok" } catch (e) { e.message };
      assert(message == "longitude not finite") { message }
      // Longitudes wrap, as geohashEncode's do.
      assert(redisScore(38.115556, 13.361389 - 360.0) == 3479099956230698i64);
      // Redis's arithmetic, not bisection: a hair west of 0 rounds east.
      assert(redisScore(0.0, -1.0e-300) == redisScore(0.0, 0.0));
      message = do { geohashRedisDecode(-1i64); "ok" } catch (e) { e.message };
      assert(message == "Redis geohash score outside [0, 2^52)") { message }
      message = do { geohashRedisDecode(4503599627370496i64); "ok" } catch (e) { e.message };
      assert(message == "Redis geohash score outside [0, 2^52)") { message }
      message = do { geohashRedisToString(-1i64); "ok" } catch (e) { e.message };
      assert(message == "Redis geohash score outside [0, 2^52)") { message }
      // Strings: letters past the tenth don't count, but must be letters.
      assert((geohashRedisFromString("sqc8b49rny") orelse panic()) == (geohashRedisFromString("sqc8b49rnyzzz") orelse panic()));
      message = do { geohashRedisFromString("sqc8b49rnya"); "ok" } catch (e) { e.message };
      assert(message == "invalid geohash letter at 10") { message }
      // Short strings stand for their cell's center; the poles' are out.
      assert((geohashRedisFromString("S") orelse panic()) == redisScore(22.5, 22.5));
      message = do { geohashRedisFromString("zzzzz"); "ok" } catch (e) { e.message };
      assert(message == "latitude outside Redis's limits, ±85.05112878") { message }
    }
