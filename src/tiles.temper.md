# Web Mercator tiles

Web Mercator (EPSG:3857), the projection of nearly every web map, and
its slippy-map tiles: at zoom `z` the world is a square of `2^z` by
`2^z` tiles, x growing east from the antimeridian and y growing south
from the top. The square ends at about 85.0511°, the latitude where the
map is as tall as it is wide; points beyond are clamped to it. The
projection treats the Earth as a sphere of WGS84's equatorial radius,
which is why it isn't conformal on the ellipsoid; it's the map's
definition, not an error here.

    export class InvalidTile(public message: String) extends GeodessaError {}

The latitude of the map's top edge, `atan(sinh(π))` in degrees.

    export let webMercatorMaxLatitude = toDegrees(Float64.pi.sinh().atan());

    let webMercatorRadius = 6378137.0;

    let maxZoom = 30;

Projected meters, or pixels.

    export @data class MapPoint(public x: Float64, public y: Float64) {}

## Tiles

Tiles name themselves by x and y, in that order, as map URLs do
(`zoom/x/y`), though points elsewhere are latitude first.

    export class Tile(public x: Int, public y: Int, public zoom: Int) {

The tile's edges in degrees.

      public bounds(): LatLonBounds {
        let n = (1 << zoom).toFloat64();
        new LatLonBounds(
          new LatLon(tileLatitude(y.toFloat64() + 1.0, n), x.toFloat64() / n * 360.0 - 180.0),
          new LatLon(tileLatitude(y.toFloat64(), n), (x.toFloat64() + 1.0) / n * 360.0 - 180.0),
        )
      }

Bing Maps' quadkey: one digit per zoom level, from 0 to 3, the x bit
plus twice the y bit, coarsest first.

      public quadkey(): String {
        let out = new StringBuilder();
        for (var i = zoom; i > 0; i -= 1) {
          let m = 1 << (i - 1);
          var d = 0;
          if ((x & m) != 0) { d += 1; }
          if ((y & m) != 0) { d += 2; }
          out.append(d.toString());
        }
        out.toString()
      }

The tile one zoom out that holds this one, or null at zoom 0.

      public parent(): Tile? {
        if (zoom == 0) { null } else { new Tile(x >> 1, y >> 1, zoom - 1) }
      }

The four tiles one zoom in, in quadkey order.

      public children(): List<Tile> {
        let z = zoom + 1;
        [
          new Tile(2 * x, 2 * y, z), new Tile(2 * x + 1, 2 * y, z),
          new Tile(2 * x, 2 * y + 1, z), new Tile(2 * x + 1, 2 * y + 1, z),
        ]
      }

The tile a quadkey names, or an `InvalidTile` naming the first bad
digit's position (from 0).

      public static fromQuadkey(key: String): Tile throws GeodessaError {
        var x = 0;
        var y = 0;
        var zoom = 0;
        var i = String.begin;
        while (key.hasIndex(i)) {
          let d = key[i] - 48;
          if (d < 0 || d > 3 || zoom >= maxZoom) {
            throw new InvalidTile("invalid quadkey digit at ${zoom.toString()}");
          }
          x = 2 * x + (d & 1);
          y = 2 * y + (d >> 1);
          zoom += 1;
          i = key.next(i);
        }
        new Tile(x, y, zoom)
      }
    }

    let tileLatitude(y: Float64, n: Float64): Float64 {
      toDegrees((Float64.pi * (1.0 - 2.0 * y / n)).sinh().atan())
    }

## Points to tiles

The isometric latitude, `atanh(sin φ)`, of a latitude clamped to the
map.

    let mercatorY(latitude: Float64): Float64 {
      let lat = latitude.max(-webMercatorMaxLatitude).min(webMercatorMaxLatitude);
      atanh(sincosd(lat).s)
    }

A point's place on the map at a zoom: x and y in tiles, as fractions.

    let tileFractions(point: LatLon, n: Float64): MapPoint {
      let x = (angNormalize(point.lon) + 180.0) / 360.0 * n;
      let y = (1.0 - mercatorY(point.lat) / Float64.pi) / 2.0 * n;
      new MapPoint(x, y)
    }

The tile holding a point at `zoom` (0 to 30). Longitudes wrap, 180°
going to the first column with -180°; latitudes past the map's edge go
to its top or bottom row.

    export let latLonToTile(point: LatLon, zoom: Int): Tile throws GeodessaError {
      if (zoom < 0 || zoom > maxZoom) { throw new InvalidTile("zoom must be 0 to 30"); }
      if (!isFinite(point.lat) || !isFinite(point.lon)) {
        throw new InvalidTile("latitude and longitude must be finite");
      }
      let size = 1 << zoom;
      let f = tileFractions(point, size.toFloat64());
      var x = f.x.floor().toInt32Unsafe();
      if (x >= size) { x -= size; }
      let y = f.y.floor().max(0.0).min((size - 1).toFloat64()).toInt32Unsafe();
      new Tile(x, y, zoom)
    }

A point's global pixel position at `zoom`, for tiles of `tileSize`
pixels (256 by default): x from the antimeridian, y from the top.

    export let latLonToPixel(point: LatLon, zoom: Int, tileSize: Int = 256): MapPoint {
      tileFractions(point, (1 << zoom).toFloat64() * tileSize.toFloat64())
    }

## Projected meters

EPSG:3857's x and y in meters (x east, so the longitude's), latitude
clamped to the map.

    export let toWebMercator(point: LatLon): MapPoint {
      new MapPoint(webMercatorRadius * toRadians(point.lon), webMercatorRadius * mercatorY(point.lat))
    }

    export let fromWebMercator(point: MapPoint): LatLon {
      new LatLon(toDegrees((point.y / webMercatorRadius).sinh().atan()), toDegrees(point.x / webMercatorRadius))
    }

## Tests

Expected tiles from the OpenStreetMap wiki's formula for slippy-map
tile names, `asinh(tan φ)`, computed in Python, so they check
Geodessa's `atanh(sin φ)` path independently; quadkeys from Microsoft's
"Bing Maps Tile System" article.

    let near(a: Float64, b: Float64, tol: Float64): Boolean {
      (a - b).abs() <= tol
    }

    let tileOf(lat: Float64, lon: Float64, zoom: Int): Tile { latLonToTile(new LatLon(lat, lon), zoom) orelse panic() }

    let same(t: Tile, x: Int, y: Int, zoom: Int): Boolean {
      t.x == x && t.y == y && t.zoom == zoom
    }

Each case is a point, then x and y at zooms 1, 5, 10, 15, 18, and 30.

    let places: List<List<Float64>> = [
      // London, Sydney, the Statue of Liberty, Tokyo Tower, Rio's Christ
      // the Redeemer, and Reykjavík.
      [51.5074, -0.1278, 0.0, 0.0, 15.0, 10.0, 511.0, 340.0, 16372.0, 10896.0, 130978.0, 87169.0, 536489733.0, 357046561.0],
      [-33.8688, 151.2093, 1.0, 1.0, 29.0, 19.0, 942.0, 614.0, 30147.0, 19663.0, 241179.0, 157310.0, 987870216.0, 644344148.0],
      [40.6892, -74.0445, 0.0, 0.0, 9.0, 12.0, 301.0, 385.0, 9644.0, 12322.0, 77154.0, 98583.0, 316024588.0, 403799155.0],
      [35.6586, 139.7454, 1.0, 0.0, 28.0, 12.0, 909.0, 403.0, 29103.0, 12905.0, 232831.0, 103246.0, 953677802.0, 422899022.0],
      [-22.9519, -43.2105, 0.0, 1.0, 12.0, 18.0, 389.0, 579.0, 12450.0, 18531.0, 99607.0, 148250.0, 407990575.0, 607235543.0],
      [64.1466, -21.9426, 0.0, 0.0, 14.0, 8.0, 449.0, 272.0, 14386.0, 8708.0, 115093.0, 69667.0, 471424558.0, 285359831.0],
    ];

    test("points to tiles") {
      let zooms = [1, 5, 10, 15, 18, 30];
      for (let p of places) {
        for (var i = 0; i < zooms.length; i += 1) {
          let t = tileOf(p[0], p[1], zooms[i]);
          let ok = t.x.toFloat64() == p[2 + 2 * i] && t.y.toFloat64() == p[3 + 2 * i] && t.zoom == zooms[i];
          assert(ok) { "${p[0].toString()} z${zooms[i].toString()}: ${t.x.toString()} ${t.y.toString()}" }
        }
      }
    }

    test("edges: the clamp, the antimeridian, the poles") {
      assert(near(webMercatorMaxLatitude, 85.0511287798066, 1.0e-13));
      assert(same(tileOf(0.0, 0.0, 0), 0, 0, 0));
      assert(same(tileOf(0.0, 0.0, 1), 1, 1, 1));
      assert(same(tileOf(90.0, -180.0, 3), 0, 0, 3));
      assert(same(tileOf(-90.0, 180.0, 3), 0, 7, 3));
      assert(same(tileOf(89.0, 179.999, 2), 3, 0, 2));
      assert(same(tileOf(-85.06, 540.0, 4), 0, 15, 4));
      var message = do { latLonToTile(new LatLon(0.0, 0.0), 31); "ok" } catch (e) { e.message };
      assert(message == "zoom must be 0 to 30") { message };
      message = do { latLonToTile(new LatLon(NaN, 0.0), 3); "ok" } catch (e) { e.message };
      assert(message == "latitude and longitude must be finite") { message };
    }

    test("tile bounds") {
      let w = new Tile(0, 0, 0).bounds();
      assert(near(w.north, 85.0511287798066, 1.0e-12) && near(w.south, -85.0511287798066, 1.0e-12));
      assert(w.west == -180.0 && w.east == 180.0);
      let l = new Tile(4093, 2723, 13).bounds();
      assert(near(l.south, 51.50874245880333, 1.0e-12) && near(l.north, 51.53608560178475, 1.0e-12));
      assert(l.west == -0.1318359375 && l.east == -0.087890625);
      assert(l.southWest.lat == l.south && l.northEast.lon == l.east);
      let q = new Tile(1, 1, 1).bounds();
      assert(isZero(q.north) && q.west == 0.0 && q.east == 180.0);
      // Every point maps into its tile's bounds.
      for (let p of places) {
        let b = tileOf(p[0], p[1], 15).bounds();
        assert(b.south <= p[0] && p[0] <= b.north && b.west <= p[1] && p[1] <= b.east);
      }
    }

    test("quadkeys") {
      // The Bing Maps Tile System article's example.
      assert(new Tile(3, 5, 3).quadkey() == "213");
      assert(new Tile(0, 0, 0).quadkey() == "");
      assert(tileOf(51.5074, -0.1278, 15).quadkey() == "031313131130100");
      let t = Tile.fromQuadkey("213") orelse panic();
      assert(same(t, 3, 5, 3));
      for (let p of places) {
        let a = tileOf(p[0], p[1], 18);
        let b = Tile.fromQuadkey(a.quadkey()) orelse panic();
        assert(same(b, a.x, a.y, 18));
      }
      let message = do { Tile.fromQuadkey("0124"); "ok" } catch (e) { e.message };
      assert(message == "invalid quadkey digit at 3") { message };
    }

    test("parent and children") {
      let t = new Tile(4093, 2723, 13);
      let p = t.parent() ?? panic();
      assert(same(p, 2046, 1361, 12));
      let c = t.children();
      assert(c.length == 4 && same(c[0], 8186, 5446, 14) && same(c[3], 8187, 5447, 14));
    }

    test("EPSG:3857 meters and pixels") {
      let london = new LatLon(51.5074, -0.1278);
      let m = toWebMercator(london);
      assert(near(m.x, -14226.630923380362, 1.0e-7) && near(m.y, 6711542.475587636, 1.0e-7));
      let s = toWebMercator(new LatLon(-33.8688, 151.2093));
      assert(near(s.x, 16832542.27920734, 1.0e-7) && near(s.y, -4011198.6473075734, 1.0e-7));
      let corner = toWebMercator(new LatLon(webMercatorMaxLatitude, 180.0));
      assert(near(corner.x, 20037508.342789244, 1.0e-7) && near(corner.y, 20037508.342789244, 1.0e-6));
      let back = fromWebMercator(m);
      assert(near(back.lat, 51.5074, 1.0e-12) && near(back.lon, -0.1278, 1.0e-12));
      let px = latLonToPixel(london, 10, 256);
      assert(near(px.x, 130978.93888, 1.0e-6) && near(px.y, 87169.57060054864, 1.0e-6));
      let px2 = latLonToPixel(new LatLon(-33.8688, 151.2093), 3, 512);
      assert(near(px2.x, 3768.4258133333333, 1.0e-8) && near(px2.y, 2457.9778619751473, 1.0e-8));
    }
