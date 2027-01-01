# GeoJSON

GeoJSON ([RFC 7946]) read from text or from std/json trees, checked,
and written back. A GeoJSON text holds one object: a geometry, a
feature (a geometry with properties), or a collection of features.

GeoJSON writes positions longitude first, `[lon, lat]`, or
`[lon, lat, altitude]`; Geodessa keeps each as a `Position` holding a
`LatLon`, so the order matters only inside the JSON, and parsing and
formatting take care of it.

    let {
      JsonSyntaxTree, JsonObject, JsonArray, JsonNumeric, JsonString, JsonNull,
      JsonFloat64, JsonNumericToken, JsonTextProducer, parseJson,
    } = import("std/json");

[RFC 7946]: https://www.rfc-editor.org/rfc/rfc7946

## Objects

A position: a point, and its altitude in meters above the WGS 84
ellipsoid, or null when there's none.

    export @data class Position(public point: LatLon, public altitude: Float64? = null) {
      public get lat(): Float64 { point.lat }
      public get lon(): Float64 { point.lon }
    }

A bounding box, from its south-west corner to its north-east one, with
the lowest and highest altitudes when there are any. Unlike
`LatLonBounds`, a box across the antimeridian has `west` past `east`,
as RFC 7946 writes it.

    export @data class BoundingBox(
      public southWest: LatLon,
      public northEast: LatLon,
      public minAltitude: Float64? = null,
      public maxAltitude: Float64? = null,
    ) {
      public get south(): Float64 { southWest.lat }
      public get west(): Float64 { southWest.lon }
      public get north(): Float64 { northEast.lat }
      public get east(): Float64 { northEast.lon }
    }

Every GeoJSON object may have a bounding box, and members GeoJSON
doesn't define (foreign members), kept as std/json trees in the order
they came, and written back after the object's own members.

    export sealed interface GeoJson {
      public bbox: BoundingBox?;
      public foreignMembers: Map<String, JsonSyntaxTree>;
    }

    let noMembers = new Map<String, JsonSyntaxTree>([]);

The seven geometries. A line string has two or more positions, and a
polygon is a list of linear rings: closed line strings of four or
more positions, first and last the same, the exterior ring first and
any holes after. Empty coordinates (`[]`) are empty geometries, but
for a point, which has no empty form: a feature with no location has a
null geometry instead.

    export sealed interface Geometry extends GeoJson {}

    export class Point(
      public position: Position,
      public bbox: BoundingBox? = null,
      public foreignMembers: Map<String, JsonSyntaxTree> = noMembers,
    ) extends Geometry {}

    export class MultiPoint(
      public positions: List<Position>,
      public bbox: BoundingBox? = null,
      public foreignMembers: Map<String, JsonSyntaxTree> = noMembers,
    ) extends Geometry {}

    export class LineString(
      public positions: List<Position>,
      public bbox: BoundingBox? = null,
      public foreignMembers: Map<String, JsonSyntaxTree> = noMembers,
    ) extends Geometry {}

    export class MultiLineString(
      public lines: List<List<Position>>,
      public bbox: BoundingBox? = null,
      public foreignMembers: Map<String, JsonSyntaxTree> = noMembers,
    ) extends Geometry {}

    export class Polygon(
      public rings: List<List<Position>>,
      public bbox: BoundingBox? = null,
      public foreignMembers: Map<String, JsonSyntaxTree> = noMembers,
    ) extends Geometry {
      /** Where the point is: inside, outside, or on the boundary (see point-in-polygon). */
      public locate(point: LatLon, edges: EdgeModel): PointLocation { locateInRings(point, rings, edges) }
      /** Whether the point is inside or on the boundary. */
      public contains(point: LatLon, edges: EdgeModel): Boolean { locate(point, edges) != pointOutside }
    }

    export class MultiPolygon(
      public polygons: List<List<List<Position>>>,
      public bbox: BoundingBox? = null,
      public foreignMembers: Map<String, JsonSyntaxTree> = noMembers,
    ) extends Geometry {
      public locate(point: LatLon, edges: EdgeModel): PointLocation { locateInPolygons(point, polygons, edges) }
      public contains(point: LatLon, edges: EdgeModel): Boolean { locate(point, edges) != pointOutside }
    }

    export class GeometryCollection(
      public geometries: List<Geometry>,
      public bbox: BoundingBox? = null,
      public foreignMembers: Map<String, JsonSyntaxTree> = noMembers,
    ) extends Geometry {}

A feature: a geometry, or null for one with no location; its
properties, any JSON object, or null; and its identifier, a JSON string
or number, or null for none.

    export class Feature(
      public geometry: Geometry?,
      public properties: JsonObject?,
      public id: JsonSyntaxTree? = null,
      public bbox: BoundingBox? = null,
      public foreignMembers: Map<String, JsonSyntaxTree> = noMembers,
    ) extends GeoJson {}

    export class FeatureCollection(
      public features: List<Feature>,
      public bbox: BoundingBox? = null,
      public foreignMembers: Map<String, JsonSyntaxTree> = noMembers,
    ) extends GeoJson {}

## Errors

Anything that isn't GeoJSON, as text or as a tree, or an object that
can't be written as GeoJSON, throws an `InvalidGeoJson` saying what's
wrong, and where: `path` is the RFC 9535 normalized path of the JSON
value at fault, such as `$['features'][2]['geometry']['coordinates']`,
or empty when the text isn't JSON at all.

    export class InvalidGeoJson(public message: String, public path: String) extends GeodessaError {
      public toString(): String { if (path == "") { message } else { "${message} at ${path}" } }
    }

## Parsing

`parseGeoJson` reads GeoJSON text, by std/json's `parseJson`, and
`geoJsonFromTree` a std/json tree. Both check every rule of RFC 7946
that a parser can check:

- Every GeoJSON object is a JSON object with a `type` from the nine,
  spelled exactly; a feature's `geometry` is a geometry or null, and its
  `properties` an object or null, both required; a collection's
  `features` holds features, and `geometries` geometries.
- Positions are two or three numbers, finite, with latitudes in [-90,
  90] (any longitude). RFC 7946 lets parsers ignore a fourth number and
  more, whose meaning it leaves open, but Geodessa refuses them rather
  than lose them.
- A line string has two or more positions; a linear ring four or more,
  its first and last positions the same, altitude included.
- A bounding box is four numbers, or six with altitudes, south no
  further north than north and the lowest altitude no higher than the
  highest, latitudes in [-90, 90]; six only when some position has an
  altitude, and four only when some position has none.
- Members that define other kinds of objects aren't allowed (a feature
  can't have `coordinates`, a geometry can't have `properties`, and so
  on, as RFC 7946 section 7.1 says), and nor are duplicate members in a
  GeoJSON object, which JSON parsers read in different ways.

Two rules aren't checked: that holes lie inside their exterior ring
(see [Holes](#holes)), and the right-hand rule for windings, which
parsers shouldn't reject for (see [Winding](#winding)). Other members are foreign members, kept
as they are, and a foreign member's contents are never read as GeoJSON,
whatever they look like.

    export let parseGeoJson(text: String): GeoJson throws GeodessaError {
      let tree = do {
        parseJson(text)
      } catch (e) {
        throw new InvalidGeoJson("invalid JSON: ${e.problem}", "");
      };
      try geoJsonFromTree(tree)
    }

    export let geoJsonFromTree(tree: JsonSyntaxTree): GeoJson throws GeodessaError {
      let g = try readGeoJson(tree, "$");
      try checkGeoJson(g, "$");
      g
    }

Reading builds the objects, checking the JSON's shape: objects, arrays,
and numbers where they belong. The rules on values (latitudes, ring
closure, lengths, bounding boxes) are checked after, by the same code
that checks what's formatted.

    let member(path: String, name: String): String { "${path}['${name}']" }
    let element(path: String, i: Int): String { "${path}[${i.toString()}]" }

    let geometryTypes = [
      "Point", "MultiPoint", "LineString", "MultiLineString", "Polygon", "MultiPolygon", "GeometryCollection",
    ];

    let readGeoJson(tree: JsonSyntaxTree, path: String): GeoJson throws GeodessaError {
      if (!(tree is JsonObject)) { throw new InvalidGeoJson("not an object", path); }
      let o = tree as JsonObject;
      var duplicate = "";
      o.properties.forEach { k: String, vs: List<JsonSyntaxTree> =>
        if (duplicate == "" && vs.length > 1) { duplicate = k; }
      }
      if (duplicate != "") { throw new InvalidGeoJson("duplicate member \"${duplicate}\"", path); }
      let typeTree = o.propertyValueOrNull("type");
      if (typeTree == null) { throw new InvalidGeoJson("missing type", path); }
      if (!(typeTree is JsonString)) { throw new InvalidGeoJson("type must be a string", member(path, "type")); }
      let t = (typeTree as JsonString).content;
      let bbox = try readBbox(o, path);
      if (t == "Feature") {
        try forbid(o, path, "a feature", ["coordinates", "geometries", "features"]);
        let geometryTree = o.propertyValueOrNull("geometry");
        if (geometryTree == null) { throw new InvalidGeoJson("missing geometry", path); }
        let geometry: Geometry? = if (geometryTree is JsonNull) { null } else {
          let g = try readGeoJson(geometryTree, member(path, "geometry"));
          if (!(g is Geometry)) { throw new InvalidGeoJson("not a geometry", member(path, "geometry")); }
          g as Geometry
        };
        let propertiesTree = o.propertyValueOrNull("properties");
        if (propertiesTree == null) { throw new InvalidGeoJson("missing properties", path); }
        let properties: JsonObject? = when (propertiesTree) {
          is JsonObject -> propertiesTree;
          is JsonNull -> null;
          else -> throw new InvalidGeoJson("properties must be an object or null", member(path, "properties"));
        };
        let id = o.propertyValueOrNull("id");
        return new Feature(geometry, properties, id, bbox, foreign(o, featureMembers));
      }
      if (t == "FeatureCollection") {
        try forbid(o, path, "a feature collection", ["coordinates", "geometries", "geometry", "properties"]);
        let list = try memberArray(o, path, "features");
        let features = new ListBuilder<Feature>();
        for (var i = 0; i < list.length; i += 1) {
          let f = try readGeoJson(list[i], element(member(path, "features"), i));
          if (!(f is Feature)) { throw new InvalidGeoJson("not a feature", element(member(path, "features"), i)); }
          features.add(f as Feature);
        }
        return new FeatureCollection(features.toList(), bbox, foreign(o, collectionMembers));
      }
      if (!listHas(geometryTypes, t)) {
        throw new InvalidGeoJson("unknown type \"${t}\"", member(path, "type"));
      }
      try forbid(o, path, "a geometry", ["geometry", "properties", "features"]);
      if (t == "GeometryCollection") {
        try forbid(o, path, "a GeometryCollection", ["coordinates"]);
        let list = try memberArray(o, path, "geometries");
        let geometries = new ListBuilder<Geometry>();
        for (var i = 0; i < list.length; i += 1) {
          let g = try readGeoJson(list[i], element(member(path, "geometries"), i));
          if (!(g is Geometry)) { throw new InvalidGeoJson("not a geometry", element(member(path, "geometries"), i)); }
          geometries.add(g as Geometry);
        }
        return new GeometryCollection(geometries.toList(), bbox, foreign(o, collectionGeometryMembers));
      }
      try forbid(o, path, "a ${t}", ["geometries"]);
      let coordinates = try memberArray(o, path, "coordinates");
      let at = member(path, "coordinates");
      let others = foreign(o, geometryMembers);
      when (t) {
        "Point" -> new Point(try readPosition(new JsonArray(coordinates), at), bbox, others);
        "MultiPoint" -> new MultiPoint(try readPositions(coordinates, at), bbox, others);
        "LineString" -> new LineString(try readPositions(coordinates, at), bbox, others);
        "MultiLineString" -> new MultiLineString(try readLines(coordinates, at), bbox, others);
        "Polygon" -> new Polygon(try readLines(coordinates, at), bbox, others);
        else -> do {
          let polygons = new ListBuilder<List<List<Position>>>();
          for (var i = 0; i < coordinates.length; i += 1) {
            polygons.add(try readLines(try arrayAt(coordinates[i], element(at, i)), element(at, i)));
          }
          new MultiPolygon(polygons.toList(), bbox, others)
        }
      }
    }

Each kind's own members, and the members that would make it another
kind.

    let geometryMembers = ["type", "bbox", "coordinates"];
    let collectionGeometryMembers = ["type", "bbox", "geometries"];
    let featureMembers = ["type", "bbox", "id", "geometry", "properties"];
    let collectionMembers = ["type", "bbox", "features"];
    let reservedMembers = ["type", "bbox", "coordinates", "geometries", "geometry", "properties", "features"];

    let listHas(xs: List<String>, x: String): Boolean {
      for (let y of xs) { if (y == x) { return true; } }
      false
    }

    let forbid(o: JsonObject, path: String, kind: String, names: List<String>): Void throws GeodessaError {
      for (let name of names) {
        if (o.properties.has(name)) { throw new InvalidGeoJson("${kind} can't have ${name}", path); }
      }
    }

    let foreign(o: JsonObject, own: List<String>): Map<String, JsonSyntaxTree> {
      let out = new MapBuilder<String, JsonSyntaxTree>();
      o.properties.forEach { k: String, vs: List<JsonSyntaxTree> =>
        if (!listHas(own, k)) { out[k] = vs[0]; }
      }
      out.toMap()
    }

    let memberArray(o: JsonObject, path: String, name: String): List<JsonSyntaxTree> throws GeodessaError {
      let tree = o.propertyValueOrNull(name);
      if (tree == null) { throw new InvalidGeoJson("missing ${name}", path); }
      if (!(tree is JsonArray)) { throw new InvalidGeoJson("${name} must be an array", member(path, name)); }
      (tree as JsonArray).elements
    }

    let arrayAt(tree: JsonSyntaxTree, path: String): List<JsonSyntaxTree> throws GeodessaError {
      if (!(tree is JsonArray)) { throw new InvalidGeoJson("coordinates must be arrays", path); }
      (tree as JsonArray).elements
    }

    let readNumber(tree: JsonSyntaxTree, path: String): Float64 throws GeodessaError {
      if (!(tree is JsonNumeric)) { throw new InvalidGeoJson("not a number", path); }
      let x = (tree as JsonNumeric).asFloat64() orelse NaN;
      if (!isFinite(x)) { throw new InvalidGeoJson("not a finite number", path); }
      x
    }

    let readPosition(tree: JsonSyntaxTree, path: String): Position throws GeodessaError {
      if (!(tree is JsonArray)) { throw new InvalidGeoJson("a position must be an array", path); }
      let xs = (tree as JsonArray).elements;
      if (xs.length < 2 || xs.length > 3) { throw new InvalidGeoJson("a position needs 2 or 3 numbers", path); }
      let lon = try readNumber(xs[0], element(path, 0));
      let lat = try readNumber(xs[1], element(path, 1));
      let altitude: Float64? = if (xs.length == 3) { try readNumber(xs[2], element(path, 2)) } else { null };
      new Position(new LatLon(lat, lon), altitude)
    }

    let readPositions(trees: List<JsonSyntaxTree>, path: String): List<Position> throws GeodessaError {
      let out = new ListBuilder<Position>();
      for (var i = 0; i < trees.length; i += 1) {
        out.add(try readPosition(trees[i], element(path, i)));
      }
      out.toList()
    }

    let readLines(trees: List<JsonSyntaxTree>, path: String): List<List<Position>> throws GeodessaError {
      let out = new ListBuilder<List<Position>>();
      for (var i = 0; i < trees.length; i += 1) {
        out.add(try readPositions(try arrayAt(trees[i], element(path, i)), element(path, i)));
      }
      out.toList()
    }

A bounding box: west, south, east, north, or with altitudes, west,
south, lowest, east, north, highest.

    let readBbox(o: JsonObject, path: String): BoundingBox? throws GeodessaError {
      let tree = o.propertyValueOrNull("bbox");
      if (tree == null) { return null; }
      let at = member(path, "bbox");
      if (!(tree is JsonArray)) { throw new InvalidGeoJson("bbox must be an array", at); }
      let xs = (tree as JsonArray).elements;
      if (xs.length != 4 && xs.length != 6) { throw new InvalidGeoJson("a bounding box needs 4 or 6 numbers", at); }
      let v = new ListBuilder<Float64>();
      for (var i = 0; i < xs.length; i += 1) { v.add(try readNumber(xs[i], element(at, i))); }
      if (xs.length == 4) {
        new BoundingBox(new LatLon(v[1], v[0]), new LatLon(v[3], v[2]))
      } else {
        new BoundingBox(new LatLon(v[1], v[0]), new LatLon(v[4], v[3]), v[2], v[5])
      }
    }

## Checking

The rules on values, for what's parsed and what's formatted alike.

    let checkGeoJson(g: GeoJson, path: String): Void throws GeodessaError {
      let at = member(path, "coordinates");
      when (g) {
        is Point -> try checkPosition(g.position, at);
        is MultiPoint -> try checkPositions(g.positions, at);
        is LineString -> try checkLine(g.positions, at, true);
        is MultiLineString -> for (var i = 0; i < g.lines.length; i += 1) {
          try checkLine(g.lines[i], element(at, i), false);
        }
        is Polygon -> try checkRings(g.rings, at);
        is MultiPolygon -> for (var i = 0; i < g.polygons.length; i += 1) {
          try checkRings(g.polygons[i], element(at, i));
        }
        is GeometryCollection -> for (var i = 0; i < g.geometries.length; i += 1) {
          try checkGeoJson(g.geometries[i], element(member(path, "geometries"), i));
        }
        is Feature -> do {
          let id = g.id;
          if (id != null && !(id is JsonString) && !(id is JsonNumeric)) {
            throw new InvalidGeoJson("id must be a string or a number", member(path, "id"));
          }
          let geometry = g.geometry;
          if (geometry != null) { try checkGeoJson(geometry, member(path, "geometry")); }
        }
        is FeatureCollection -> for (var i = 0; i < g.features.length; i += 1) {
          try checkGeoJson(g.features[i], element(member(path, "features"), i));
        }
        else -> do {}
      }
      let bbox = g.bbox;
      if (bbox != null) { try checkBbox(g, bbox, member(path, "bbox")); }
      var reserved = "";
      g.foreignMembers.forEach { k: String, v: JsonSyntaxTree =>
        if (reserved == "" && (listHas(reservedMembers, k) || (k == "id" && g is Feature))) { reserved = k; }
      }
      if (reserved != "") { throw new InvalidGeoJson("foreign member \"${reserved}\" is GeoJSON's own", path); }
    }

    let checkPosition(p: Position, path: String): Void throws GeodessaError {
      if (!isFinite(p.lon)) { throw new InvalidGeoJson("not a finite number", element(path, 0)); }
      try checkLatitude(p.lat, element(path, 1));
      let altitude = p.altitude;
      if (altitude != null && !isFinite(altitude)) { throw new InvalidGeoJson("not a finite number", element(path, 2)); }
    }

    let checkLatitude(lat: Float64, path: String): Void throws GeodessaError {
      if (!isFinite(lat)) { throw new InvalidGeoJson("not a finite number", path); }
      if (lat < -90.0 || lat > 90.0) { throw new InvalidGeoJson("latitude must be in [-90, 90]", path); }
    }

    let checkPositions(ps: List<Position>, path: String): Void throws GeodessaError {
      for (var i = 0; i < ps.length; i += 1) { try checkPosition(ps[i], element(path, i)); }
    }

A line string, which may be empty only as a whole geometry.

    let checkLine(ps: List<Position>, path: String, mayBeEmpty: Boolean): Void throws GeodessaError {
      if (ps.length < 2 && !(mayBeEmpty && ps.length == 0)) {
        throw new InvalidGeoJson("a line string needs 2 or more positions", path);
      }
      try checkPositions(ps, path);
    }

    let checkRings(rings: List<List<Position>>, path: String): Void throws GeodessaError {
      for (var i = 0; i < rings.length; i += 1) {
        let ring = rings[i];
        let at = element(path, i);
        if (ring.length < 4) { throw new InvalidGeoJson("a linear ring needs 4 or more positions", at); }
        if (!samePosition(ring[0], ring[ring.length - 1])) {
          throw new InvalidGeoJson("a linear ring must end where it starts", at);
        }
        try checkPositions(ring, at);
      }
    }

    let samePosition(a: Position, b: Position): Boolean {
      let x = a.altitude;
      let y = b.altitude;
      a.lat == b.lat && a.lon == b.lon && (if (x == null) { y == null } else { y != null && x == y })
    }

    let checkBbox(g: GeoJson, b: BoundingBox, path: String): Void throws GeodessaError {
      let low = b.minAltitude;
      let high = b.maxAltitude;
      if ((low == null) != (high == null)) {
        throw new InvalidGeoJson("a bounding box needs both altitudes or neither", path);
      }
      let three = low != null;
      let northIndex = if (three) { 4 } else { 3 };
      if (!isFinite(b.west)) { throw new InvalidGeoJson("not a finite number", element(path, 0)); }
      try checkLatitude(b.south, element(path, 1));
      if (!isFinite(b.east)) { throw new InvalidGeoJson("not a finite number", element(path, northIndex - 1)); }
      try checkLatitude(b.north, element(path, northIndex));
      if (b.south > b.north) {
        throw new InvalidGeoJson("a bounding box's south must not be north of its north", path);
      }
      if (low != null && high != null) {
        if (!isFinite(low)) { throw new InvalidGeoJson("not a finite number", element(path, 2)); }
        if (!isFinite(high)) { throw new InvalidGeoJson("not a finite number", element(path, 5)); }
        if (low > high) {
          throw new InvalidGeoJson("a bounding box's lowest altitude must not be above its highest", path);
        }
      }
      let dims = new Dimensions();
      countDimensions(g, dims);
      if (three && dims.with == 0 && dims.without > 0) {
        throw new InvalidGeoJson("a bounding box with altitudes needs positions with altitudes", path);
      }
      if (!three && dims.without == 0 && dims.with > 0) {
        throw new InvalidGeoJson("a bounding box without altitudes needs positions without", path);
      }
    }

How many positions have altitudes, and how many don't, which says
what a bounding box's numbers should be.

    class Dimensions {
      public var with: Int = 0;
      public var without: Int = 0;

      public count(ps: List<Position>): Void {
        for (let p of ps) {
          if (p.altitude == null) { without += 1; } else { with += 1; }
        }
      }
    }

    let countDimensions(g: GeoJson, dims: Dimensions): Void {
      when (g) {
        is Point -> dims.count([g.position]);
        is MultiPoint -> dims.count(g.positions);
        is LineString -> dims.count(g.positions);
        is MultiLineString -> for (let line of g.lines) { dims.count(line); }
        is Polygon -> for (let ring of g.rings) { dims.count(ring); }
        is MultiPolygon -> for (let rings of g.polygons) {
          for (let ring of rings) { dims.count(ring); }
        }
        is GeometryCollection -> for (let part of g.geometries) { countDimensions(part, dims); }
        is Feature -> do {
          let geometry = g.geometry;
          if (geometry != null) { countDimensions(geometry, dims); }
        }
        is FeatureCollection -> for (let f of g.features) { countDimensions(f, dims); }
        else -> do {}
      }
    }

## Formatting

`formatGeoJson` writes compact GeoJSON text, and `geoJsonToTree` a
std/json tree, both checked by the same rules first, so they never
write what `parseGeoJson` would refuse. The output is the same on
every backend: members in a fixed order (`type`, then `id`, `bbox`, and
the object's own members, then the foreign members, as they came), and
numbers written in one style, the shortest decimal that reads back as
the same number (`100.0`, `0.1`, `-0.0`, `1.0e21`, `1.5e-7`), so
parsing what was formatted gives back the same objects. Numbers in
properties and foreign members are written the same way.

    export let formatGeoJson(g: GeoJson): String throws GeodessaError {
      let out = new JsonTextProducer();
      (try geoJsonToTree(g)).produce(out);
      out.toJsonString() orelse panic()
    }

    export let geoJsonToTree(g: GeoJson): JsonSyntaxTree throws GeodessaError {
      try checkGeoJson(g, "$");
      try treeOf(g, "$")
    }

The tree, its numbers as `JsonNumericToken`s in the one style (see
[Numbers](#numbers)), which std/json writes as they are.

    class TreeBuilder {
      private members: MapBuilder<String, List<JsonSyntaxTree>> = new MapBuilder<String, List<JsonSyntaxTree>>();

      public put(key: String, value: JsonSyntaxTree): Void { members[key] = [value]; }

      public toTree(): JsonSyntaxTree { new JsonObject(members.toMap()) }
    }

    let treeOf(g: GeoJson, path: String): JsonSyntaxTree throws GeodessaError {
      let o = new TreeBuilder();
      o.put("type", new JsonString(typeName(g)));
      if (g is Feature) {
        let id = g.id;
        if (id != null) { o.put("id", try canonicalTree(id, member(path, "id"))); }
      }
      let bbox = g.bbox;
      if (bbox != null) {
        let xs = new ListBuilder<JsonSyntaxTree>();
        xs.add(numberTree(bbox.west));
        xs.add(numberTree(bbox.south));
        let low = bbox.minAltitude;
        if (low != null) { xs.add(numberTree(low)); }
        xs.add(numberTree(bbox.east));
        xs.add(numberTree(bbox.north));
        let high = bbox.maxAltitude;
        if (high != null) { xs.add(numberTree(high)); }
        o.put("bbox", new JsonArray(xs.toList()));
      }
      when (g) {
        is Point -> o.put("coordinates", positionTree(g.position));
        is MultiPoint -> o.put("coordinates", positionsTree(g.positions));
        is LineString -> o.put("coordinates", positionsTree(g.positions));
        is MultiLineString -> o.put("coordinates", linesTree(g.lines));
        is Polygon -> o.put("coordinates", linesTree(g.rings));
        is MultiPolygon -> o.put("coordinates", new JsonArray(g.polygons.map { rings => linesTree(rings) }));
        is GeometryCollection -> do {
          let parts = new ListBuilder<JsonSyntaxTree>();
          for (var i = 0; i < g.geometries.length; i += 1) {
            parts.add(try treeOf(g.geometries[i], element(member(path, "geometries"), i)));
          }
          o.put("geometries", new JsonArray(parts.toList()));
        }
        is Feature -> do {
          let geometry = g.geometry;
          o.put("geometry", if (geometry == null) { new JsonNull() } else { try treeOf(geometry, member(path, "geometry")) });
          let properties = g.properties;
          o.put("properties", if (properties == null) { new JsonNull() } else { try canonicalTree(properties, member(path, "properties")) });
        }
        is FeatureCollection -> do {
          let fs = new ListBuilder<JsonSyntaxTree>();
          for (var i = 0; i < g.features.length; i += 1) {
            fs.add(try treeOf(g.features[i], element(member(path, "features"), i)));
          }
          o.put("features", new JsonArray(fs.toList()));
        }
        else -> do {}
      }
      let names = new ListBuilder<String>();
      g.foreignMembers.forEach { k: String, v: JsonSyntaxTree => names.add(k); }
      for (let k of names.toList()) {
        o.put(k, try canonicalTree(g.foreignMembers.getOr(k, new JsonNull()), member(path, k)));
      }
      o.toTree()
    }

    let typeName(g: GeoJson): String {
      when (g) {
        is Point -> "Point";
        is MultiPoint -> "MultiPoint";
        is LineString -> "LineString";
        is MultiLineString -> "MultiLineString";
        is Polygon -> "Polygon";
        is MultiPolygon -> "MultiPolygon";
        is GeometryCollection -> "GeometryCollection";
        is Feature -> "Feature";
        else -> "FeatureCollection";
      }
    }

    let numberTree(x: Float64): JsonSyntaxTree { new JsonNumericToken(jsonNumber(x)) }

    let positionTree(q: Position): JsonSyntaxTree {
      let altitude = q.altitude;
      new JsonArray(if (altitude == null) {
        [numberTree(q.lon), numberTree(q.lat)]
      } else {
        [numberTree(q.lon), numberTree(q.lat), numberTree(altitude)]
      })
    }

    let positionsTree(qs: List<Position>): JsonSyntaxTree { new JsonArray(qs.map { q => positionTree(q) }) }

    let linesTree(lines: List<List<Position>>): JsonSyntaxTree { new JsonArray(lines.map { line => positionsTree(line) }) }

A JSON value from properties or a foreign member, with its doubles in
the one style; other numbers stay as they came. A double that isn't
finite, which JSON can't write, throws.

    let canonicalTree(t: JsonSyntaxTree, path: String): JsonSyntaxTree throws GeodessaError {
      when (t) {
        is JsonObject -> do {
          let members = new MapBuilder<String, List<JsonSyntaxTree>>();
          let names = new ListBuilder<String>();
          t.properties.forEach { k: String, vs: List<JsonSyntaxTree> => names.add(k); }
          for (let k of names.toList()) {
            let vs = t.properties.getOr(k, []);
            let out = new ListBuilder<JsonSyntaxTree>();
            for (let v of vs) { out.add(try canonicalTree(v, member(path, k))); }
            members[k] = out.toList();
          }
          new JsonObject(members.toMap())
        }
        is JsonArray -> do {
          let out = new ListBuilder<JsonSyntaxTree>();
          for (var i = 0; i < t.elements.length; i += 1) {
            out.add(try canonicalTree(t.elements[i], element(path, i)));
          }
          new JsonArray(out.toList())
        }
        is JsonFloat64 -> do {
          if (!isFinite(t.content)) { throw new InvalidGeoJson("not a finite number", path); }
          numberTree(t.content)
        }
        else -> t;
      }
    }

### Numbers

Each language formats doubles its own way (`1.5e-07` or `1.5E-7`,
`12345678.0` or `1.2345678e7`, `4.9e-324` or `5.0e-324`), so numbers
pass through one formatter on their way out, whatever tree they came
from. It takes the digits the language gives, drops any it doesn't
need to read back the same number, and writes them in one style:
plainly from 10⁻⁶ up to below 10²¹ (`0.000123`, `100.0`), and
otherwise with an exponent (`1.5e-7`, `1.0e21`), as JavaScript does,
but with Temper's `.0`. A limit: Temper's Lua (as of the pinned
compiler) gives only 16 digits, so a number that needs 17 comes out
rounded there, while every other backend writes it exactly.

A finite double as JSON. The language's text gives the digits `d` and
the exponent `n`, as the value 0.d × 10ⁿ.

    let jsonNumber(x: Float64): String {
      // Each language's own text for the number.
      let cps = codePoints(x.toString());
      let digits = new ListBuilder<Int>();
      var negative = false;
      var point = -1;
      var exponent = 0;
      var i = 0;
      if (i < cps.length && cps[i] == 45) {
        negative = true;
        i += 1;
      }
      while (i < cps.length && cps[i] != 101 && cps[i] != 69) {
        let c = cps[i];
        if (c == 46) { point = digits.length; } else { digits.add(c - 48); }
        i += 1;
      }
      if (point < 0) { point = digits.length; }
      if (i < cps.length) {
        i += 1;
        var exponentSign = 1;
        if (i < cps.length && (cps[i] == 43 || cps[i] == 45)) {
          if (cps[i] == 45) { exponentSign = -1; }
          i += 1;
        }
        while (i < cps.length) {
          exponent = exponent * 10 + cps[i] - 48;
          i += 1;
        }
        exponent *= exponentSign;
      }
      // Without leading and trailing zeros.
      var begin = 0;
      while (begin < digits.length && digits[begin] == 0) { begin += 1; }
      var end = digits.length;
      while (end > begin && digits[end - 1] == 0) { end -= 1; }
      let sign = if (negative) { "-" } else { "" };
      if (begin == end) { return "${sign}0.0"; }
      let d = digits.slice(begin, end);
      let n = point - begin + exponent;
      // Some languages give more digits than needed (4.9e-324 for
      // 5.0e-324, or 17 where 16 do); the fewest that
      // read back the same are better. Fewer digits failing means no
      // fewer still work, so the search stops there.
      var best = d;
      var bestN = n;
      if (d.length >= 2) {
        for (var k = d.length - 1; k >= 1; k -= 1) {
          let r = roundedDigits(d, k);
          let m = n + r.length - k;
          if ((styled(sign, r, m).toFloat64() orelse NaN) != x) { break; }
          best = trimmed(r);
          bestN = m;
        }
      }
      styled(sign, best, bestN)
    }

`d` rounded half up to `k` digits, with one more in front if it
carried (999 → 1000).

    let roundedDigits(d: List<Int>, k: Int): List<Int> {
      let out = d.slice(0, k).toListBuilder();
      if (d[k] >= 5) {
        var j = k - 1;
        while (j >= 0 && out[j] == 9) {
          out[j] = 0;
          j -= 1;
        }
        if (j >= 0) { out[j] = out[j] + 1; } else { out.add(1, 0); }
      }
      out.toList()
    }

    let trimmed(d: List<Int>): List<Int> {
      var end = d.length;
      while (end > 1 && d[end - 1] == 0) { end -= 1; }
      d.slice(0, end)
    }

    let styled(sign: String, d: List<Int>, n: Int): String {
      let out = new StringBuilder();
      out.append(sign);
      let k = d.length;
      if (n > 21 || n <= -6) {
        out.append(digitText[d[0]]);
        out.append(".");
        if (k == 1) { out.append("0"); }
        for (var j = 1; j < k; j += 1) { out.append(digitText[d[j]]); }
        out.append("e${(n - 1).toString()}");
      } else if (n <= 0) {
        out.append("0.");
        for (var j = 0; j < -n; j += 1) { out.append("0"); }
        for (let c of d) { out.append(digitText[c]); }
      } else {
        for (var j = 0; j < n.max(k); j += 1) {
          if (j == n) { out.append("."); }
          out.append(if (j < k) { digitText[d[j]] } else { "0" });
        }
        if (n >= k) { out.append(".0"); }
      }
      out.toString()
    }

## Winding

RFC 7946 asks for exterior rings counterclockwise and holes clockwise
(the right-hand rule), but tells parsers not to reject polygons that
wind the other way, which GeoJSON's 2008 form allowed.
`geoJsonWindingProblems` lists the paths of the rings that wind the
wrong way, by their signed area in the longitude and latitude plane,
as RFC 7946 reads rings; rings with no area aren't listed.
`rewindGeoJson` gives the same object with those rings reversed.

    export let geoJsonWindingProblems(g: GeoJson): List<String> {
      let out = new ListBuilder<String>();
      windingProblems(g, "$", out);
      out.toList()
    }

    export let rewindGeoJson(g: GeoJson): GeoJson {
      when (g) {
        is Polygon -> new Polygon(rewound(g.rings), g.bbox, g.foreignMembers);
        is MultiPolygon -> new MultiPolygon(g.polygons.map { rings => rewound(rings) }, g.bbox, g.foreignMembers);
        is GeometryCollection -> new GeometryCollection(
          g.geometries.map { part => rewindGeoJson(part) as Geometry orelse panic() }, g.bbox, g.foreignMembers,
        );
        is Feature -> do {
          let geometry = g.geometry;
          let fixed: Geometry? = if (geometry == null) { null } else { rewindGeoJson(geometry) as Geometry orelse panic() };
          new Feature(fixed, g.properties, g.id, g.bbox, g.foreignMembers)
        }
        is FeatureCollection -> new FeatureCollection(
          g.features.map { f => rewindGeoJson(f) as Feature orelse panic() }, g.bbox, g.foreignMembers,
        );
        else -> g;
      }
    }

    let windingProblems(g: GeoJson, path: String, out: ListBuilder<String>): Void {
      let at = member(path, "coordinates");
      when (g) {
        is Polygon -> ringProblems(g.rings, at, out);
        is MultiPolygon -> for (var i = 0; i < g.polygons.length; i += 1) {
          ringProblems(g.polygons[i], element(at, i), out);
        }
        is GeometryCollection -> for (var i = 0; i < g.geometries.length; i += 1) {
          windingProblems(g.geometries[i], element(member(path, "geometries"), i), out);
        }
        is Feature -> do {
          let geometry = g.geometry;
          if (geometry != null) { windingProblems(geometry, member(path, "geometry"), out); }
        }
        is FeatureCollection -> for (var i = 0; i < g.features.length; i += 1) {
          windingProblems(g.features[i], element(member(path, "features"), i), out);
        }
        else -> do {}
      }
    }

    let ringProblems(rings: List<List<Position>>, path: String, out: ListBuilder<String>): Void {
      for (var i = 0; i < rings.length; i += 1) {
        if (windsWrong(rings[i], i == 0)) { out.add(element(path, i)); }
      }
    }

    let windsWrong(ring: List<Position>, exterior: Boolean): Boolean {
      let sign = planarAreaSign(ring);
      if (exterior) { sign < 0 } else { sign > 0 }
    }

    let rewound(rings: List<List<Position>>): List<List<Position>> {
      let out = new ListBuilder<List<Position>>();
      for (var i = 0; i < rings.length; i += 1) {
        let ring = rings[i];
        if (windsWrong(ring, i == 0)) {
          let r = ring.toListBuilder();
          r.reverse();
          out.add(r.toList());
        } else {
          out.add(ring);
        }
      }
      out.toList()
    }

## Holes

RFC 7946 says a polygon's other rings bound holes in the surface its
exterior ring bounds, so each must be inside it. Parsers don't check
that (it takes time in proportion to both rings' lengths), but
`geoJsonHoleProblems` lists the paths of the holes that aren't, with
planar edges, as GeoJSON's are, exactly (see orientation.temper.md).
A hole may touch its exterior ring, at points or along edges, as long
as no part of it is outside; a hole ring that runs between two points
on the exterior ring, with no ring's vertex between, is decided at its
midpoint. Holes meeting other holes aren't checked.

    export let geoJsonHoleProblems(g: GeoJson): List<String> {
      let out = new ListBuilder<String>();
      holeProblems(g, "$", out);
      out.toList()
    }

    let holeProblems(g: GeoJson, path: String, out: ListBuilder<String>): Void {
      let at = member(path, "coordinates");
      when (g) {
        is Polygon -> holesOutside(g.rings, at, out);
        is MultiPolygon -> for (var i = 0; i < g.polygons.length; i += 1) {
          holesOutside(g.polygons[i], element(at, i), out);
        }
        is GeometryCollection -> for (var i = 0; i < g.geometries.length; i += 1) {
          holeProblems(g.geometries[i], element(member(path, "geometries"), i), out);
        }
        is Feature -> do {
          let geometry = g.geometry;
          if (geometry != null) { holeProblems(geometry, member(path, "geometry"), out); }
        }
        is FeatureCollection -> for (var i = 0; i < g.features.length; i += 1) {
          holeProblems(g.features[i], element(member(path, "features"), i), out);
        }
        else -> do {}
      }
    }

    let holesOutside(rings: List<List<Position>>, path: String, out: ListBuilder<String>): Void {
      for (var i = 1; i < rings.length; i += 1) {
        if (holeOutside(rings[0], rings[i])) { out.add(element(path, i)); }
      }
    }

A hole is outside in part when a vertex is outside, or an edge crosses
an exterior edge, or an edge leaves between two points where it
touches the exterior ring: its ends, or exterior vertices on it.

    let holeOutside(exterior: List<Position>, hole: List<Position>): Boolean {
      let rings = [exterior];
      let on = new ListBuilder<Boolean>();
      for (let p of hole) {
        let where = locateInRings(p.point, rings, planarEdges);
        if (where == pointOutside) { return true; }
        on.add(where == pointOnBoundary);
      }
      let n = exterior.length;
      for (var i = 0; i + 1 < hole.length; i += 1) {
        let p = hole[i];
        let q = hole[i + 1];
        if (samePlace(p, q)) { continue; }
        let touches = new ListBuilder<Position>();
        for (var j = 0; j < n; j += 1) {
          let r = exterior[j];
          let s = exterior[(j + 1) % n];
          if (samePlace(r, s)) { continue; }
          if (crossesProperly(p, q, r, s)) { return true; }
          if (strictlyOn(r, p, q)) { touches.add(r); }
        }
        // The touching points in order from p, then q.
        touches.sort { (u: Position, v: Position): Int => compareAlong(p, q, u, v) };
        let last = touches.length;
        touches.add(q);
        var from = p;
        var fromOn = on[i];
        for (var k = 0; k <= last; k += 1) {
          let to = touches[k];
          let toOn = k < last || on[i + 1];
          if (fromOn && toOn && !alongRing(exterior, from, to)) {
            let mid = new LatLon((from.lat + to.lat) / 2.0, (from.lon + to.lon) / 2.0);
            if (locateInRings(mid, rings, planarEdges) == pointOutside) { return true; }
          }
          from = to;
          fromOn = toOn;
        }
      }
      false
    }

    let samePlace(p: Position, q: Position): Boolean { ieeeEq(p.lat, q.lat) && ieeeEq(p.lon, q.lon) }

    let turnOf(a: Position, b: Position, c: Position): Int { signOf(orient2d(a.lon, a.lat, b.lon, b.lat, c.lon, c.lat)) }

Whether the segments cross at a point inside both.

    let crossesProperly(p: Position, q: Position, r: Position, s: Position): Boolean {
      turnOf(p, q, r) * turnOf(p, q, s) < 0 && turnOf(r, s, p) * turnOf(r, s, q) < 0
    }

Whether `r` is on the segment from `p` to `q`, but not at its ends.

    let strictlyOn(r: Position, p: Position, q: Position): Boolean {
      turnOf(p, q, r) == 0 && !samePlace(r, p) && !samePlace(r, q) &&
        signOf(r.lon - p.lon) * signOf(q.lon - r.lon) >= 0 && signOf(r.lat - p.lat) * signOf(q.lat - r.lat) >= 0
    }

Points on the segment from `p` to `q`, by how far along they are.

    let compareAlong(p: Position, q: Position, u: Position, v: Position): Int {
      let byLon = (q.lon - p.lon).abs() >= (q.lat - p.lat).abs();
      if (byLon) { signOf(u.lon - v.lon) * signOf(q.lon - p.lon) } else { signOf(u.lat - v.lat) * signOf(q.lat - p.lat) }
    }

Whether the segment from `u` to `v` lies along one of the ring's edges.

    let alongRing(ring: List<Position>, u: Position, v: Position): Boolean {
      let n = ring.length;
      for (var j = 0; j < n; j += 1) {
        let r = ring[j];
        let s = ring[(j + 1) % n];
        if (samePlace(r, s)) { continue; }
        if (onSegment(u, r, s) && onSegment(v, r, s)) { return true; }
      }
      false
    }

    let onSegment(u: Position, r: Position, s: Position): Boolean {
      samePlace(u, r) || samePlace(u, s) || strictlyOn(u, r, s)
    }

Twice the signed area in the longitude and latitude plane,
counterclockwise positive, by the shoelace formula, relative to the
first position to keep the products small.

    let planarArea(ring: List<Position>): Float64 {
      if (ring.length < 3) { return 0.0; }
      let x0 = ring[0].lon;
      let y0 = ring[0].lat;
      var sum = 0.0;
      for (var i = 1; i + 1 < ring.length; i += 1) {
        let a = ring[i];
        let b = ring[i + 1];
        sum += (a.lon - x0) * (b.lat - y0) - (b.lon - x0) * (a.lat - y0);
      }
      sum
    }

The area's sign, exactly: the formula above, when it's farther from
zero than its rounding error can reach (a bound of (2n + 8)ε times the
sum of the products' magnitudes, ε being 2^-53, generous next to the
usual analysis, to cover the bound's own rounding); otherwise an exact
sum of `x y' - x' y` over the edges, as an expansion (see
orientation.temper.md). Rings closed or not, as the formula doesn't
care.

    let planarAreaSign(ring: List<Position>): Int {
      let n = ring.length;
      if (n < 3) { return 0; }
      let x0 = ring[0].lon;
      let y0 = ring[0].lat;
      var sum = 0.0;
      var size = 0.0;
      for (var i = 1; i + 1 < n; i += 1) {
        let a = ring[i];
        let b = ring[i + 1];
        let left = (a.lon - x0) * (b.lat - y0);
        let right = (b.lon - x0) * (a.lat - y0);
        sum += left - right;
        size += left.abs() + right.abs();
      }
      if (sum.abs() > (2.0 * n.toFloat64() + 8.0) * epsilon * size) { return signOf(sum); }
      let e = new ListBuilder<Float64>();
      for (var i = 0; i < n; i += 1) {
        let a = ring[i];
        let b = ring[(i + 1) % n];
        addProduct(e, a.lon, b.lat);
        addProduct(e, -b.lon, a.lat);
      }
      if (e.length == 0) { 0 } else { signOf(e[e.length - 1]) }
    }

## Tests

The examples are RFC 7946's own (Copyright (c) 2016 IETF Trust and the
persons identified as the document authors; see NOTICE), from its
section 1.5 and Appendix A, and the antimeridian and bounding box
examples in its sections 3.1.9 and 5.

    let rfcExamples: List<String> = [
      // Section 1.5.
      """
        "{
        "    "type": "FeatureCollection",
        "    "features": [{
        "        "type": "Feature",
        "        "geometry": {
        "            "type": "Point",
        "            "coordinates": [102.0, 0.5]
        "        },
        "        "properties": {
        "            "prop0": "value0"
        "        }
        "    }, {
        "        "type": "Feature",
        "        "geometry": {
        "            "type": "LineString",
        "            "coordinates": [
        "                [102.0, 0.0],
        "                [103.0, 1.0],
        "                [104.0, 0.0],
        "                [105.0, 1.0]
        "            ]
        "        },
        "        "properties": {
        "            "prop0": "value0",
        "            "prop1": 0.0
        "        }
        "    }, {
        "        "type": "Feature",
        "        "geometry": {
        "            "type": "Polygon",
        "            "coordinates": [
        "                [
        "                    [100.0, 0.0],
        "                    [101.0, 0.0],
        "                    [101.0, 1.0],
        "                    [100.0, 1.0],
        "                    [100.0, 0.0]
        "                ]
        "            ]
        "        },
        "        "properties": {
        "            "prop0": "value0",
        "            "prop1": {
        "                "this": "that"
        "            }
        "        }
        "    }]
        "}
      ,
      // A.1 to A.7.
      """
        "{
        "    "type": "Point",
        "    "coordinates": [100.0, 0.0]
        "}
      ,
      """
        "{
        "    "type": "LineString",
        "    "coordinates": [
        "        [100.0, 0.0],
        "        [101.0, 1.0]
        "    ]
        "}
      ,
      """
        "{
        "    "type": "Polygon",
        "    "coordinates": [
        "        [
        "            [100.0, 0.0],
        "            [101.0, 0.0],
        "            [101.0, 1.0],
        "            [100.0, 1.0],
        "            [100.0, 0.0]
        "        ]
        "    ]
        "}
      ,
      """
        "{
        "    "type": "Polygon",
        "    "coordinates": [
        "        [
        "            [100.0, 0.0],
        "            [101.0, 0.0],
        "            [101.0, 1.0],
        "            [100.0, 1.0],
        "            [100.0, 0.0]
        "        ],
        "        [
        "            [100.8, 0.8],
        "            [100.8, 0.2],
        "            [100.2, 0.2],
        "            [100.2, 0.8],
        "            [100.8, 0.8]
        "        ]
        "    ]
        "}
      ,
      """
        "{
        "    "type": "MultiPoint",
        "    "coordinates": [
        "        [100.0, 0.0],
        "        [101.0, 1.0]
        "    ]
        "}
      ,
      """
        "{
        "    "type": "MultiLineString",
        "    "coordinates": [
        "        [
        "            [100.0, 0.0],
        "            [101.0, 1.0]
        "        ],
        "        [
        "            [102.0, 2.0],
        "            [103.0, 3.0]
        "        ]
        "    ]
        "}
      ,
      """
        "{
        "    "type": "MultiPolygon",
        "    "coordinates": [
        "        [
        "            [
        "                [102.0, 2.0],
        "                [103.0, 2.0],
        "                [103.0, 3.0],
        "                [102.0, 3.0],
        "                [102.0, 2.0]
        "            ]
        "        ],
        "        [
        "            [
        "                [100.0, 0.0],
        "                [101.0, 0.0],
        "                [101.0, 1.0],
        "                [100.0, 1.0],
        "                [100.0, 0.0]
        "            ],
        "            [
        "                [100.2, 0.2],
        "                [100.2, 0.8],
        "                [100.8, 0.8],
        "                [100.8, 0.2],
        "                [100.2, 0.2]
        "            ]
        "        ]
        "    ]
        "}
      ,
      """
        "{
        "    "type": "GeometryCollection",
        "    "geometries": [{
        "        "type": "Point",
        "        "coordinates": [100.0, 0.0]
        "    }, {
        "        "type": "LineString",
        "        "coordinates": [
        "            [101.0, 0.0],
        "            [102.0, 1.0]
        "        ]
        "    }]
        "}
      ,
      // Section 3.1.9.
      """
        "{
        "    "type": "MultiLineString",
        "    "coordinates": [
        "        [
        "            [170.0, 45.0], [180.0, 45.0]
        "        ], [
        "            [-180.0, 45.0], [-170.0, 45.0]
        "        ]
        "    ]
        "}
      ,
      """
        "{
        "    "type": "MultiPolygon",
        "    "coordinates": [
        "        [
        "            [
        "                [180.0, 40.0], [180.0, 50.0], [170.0, 50.0],
        "                [170.0, 40.0], [180.0, 40.0]
        "            ]
        "        ],
        "        [
        "            [
        "                [-170.0, 40.0], [-170.0, 50.0], [-180.0, 50.0],
        "                [-180.0, 40.0], [-170.0, 40.0]
        "            ]
        "        ]
        "    ]
        "}
      ,
      // Section 5, with properties added, since it elides them.
      """
        "{
        "    "type": "Feature",
        "    "bbox": [-10.0, -10.0, 10.0, 10.0],
        "    "geometry": {
        "        "type": "Polygon",
        "        "coordinates": [
        "            [
        "                [-10.0, -10.0],
        "                [10.0, -10.0],
        "                [10.0, 10.0],
        "                [-10.0, -10.0]
        "            ]
        "        ]
        "    },
        "    "properties": null
        "}
      ,
    ];

What Geodessa writes for each, compactly.

    let rfcFormatted: List<String> = [
      """
        "{"type":"FeatureCollection","features":[{"type":"Feature","geometry":{"type":"Point","coordinates":[102.0,0.5]},"properties":{"prop0":"value0"}},{"type":"Feature","geometry":{"type":"LineString","coordinates":[[102.0,0.0],[103.0,1.0],[104.0,0.0],[105.0,1.0]]},"properties":{"prop0":"value0","prop1":0.0}},{"type":"Feature","geometry":{"type":"Polygon","coordinates":[[[100.0,0.0],[101.0,0.0],[101.0,1.0],[100.0,1.0],[100.0,0.0]]]},"properties":{"prop0":"value0","prop1":{"this":"that"}}}]}
      ,
      """
        "{"type":"Point","coordinates":[100.0,0.0]}
      ,
      """
        "{"type":"LineString","coordinates":[[100.0,0.0],[101.0,1.0]]}
      ,
      """
        "{"type":"Polygon","coordinates":[[[100.0,0.0],[101.0,0.0],[101.0,1.0],[100.0,1.0],[100.0,0.0]]]}
      ,
      """
        "{"type":"Polygon","coordinates":[[[100.0,0.0],[101.0,0.0],[101.0,1.0],[100.0,1.0],[100.0,0.0]],[[100.8,0.8],[100.8,0.2],[100.2,0.2],[100.2,0.8],[100.8,0.8]]]}
      ,
      """
        "{"type":"MultiPoint","coordinates":[[100.0,0.0],[101.0,1.0]]}
      ,
      """
        "{"type":"MultiLineString","coordinates":[[[100.0,0.0],[101.0,1.0]],[[102.0,2.0],[103.0,3.0]]]}
      ,
      """
        "{"type":"MultiPolygon","coordinates":[[[[102.0,2.0],[103.0,2.0],[103.0,3.0],[102.0,3.0],[102.0,2.0]]],[[[100.0,0.0],[101.0,0.0],[101.0,1.0],[100.0,1.0],[100.0,0.0]],[[100.2,0.2],[100.2,0.8],[100.8,0.8],[100.8,0.2],[100.2,0.2]]]]}
      ,
      """
        "{"type":"GeometryCollection","geometries":[{"type":"Point","coordinates":[100.0,0.0]},{"type":"LineString","coordinates":[[101.0,0.0],[102.0,1.0]]}]}
      ,
      """
        "{"type":"MultiLineString","coordinates":[[[170.0,45.0],[180.0,45.0]],[[-180.0,45.0],[-170.0,45.0]]]}
      ,
      """
        "{"type":"MultiPolygon","coordinates":[[[[180.0,40.0],[180.0,50.0],[170.0,50.0],[170.0,40.0],[180.0,40.0]]],[[[-170.0,40.0],[-170.0,50.0],[-180.0,50.0],[-180.0,40.0],[-170.0,40.0]]]]}
      ,
      """
        "{"type":"Feature","bbox":[-10.0,-10.0,10.0,10.0],"geometry":{"type":"Polygon","coordinates":[[[-10.0,-10.0],[10.0,-10.0],[10.0,10.0],[-10.0,-10.0]]]},"properties":null}
      ,
    ];

    let sameLatLon(p: LatLon, lat: Float64, lon: Float64): Boolean { p.lat == lat && p.lon == lon }

    /** A one-line string without the newline that ends multiline strings. */
    let oneLine(text: String): String { text.split("\n")[0] }

    let parsed(text: String): GeoJson { parseGeoJson(text) orelse panic() }

    let formatted(g: GeoJson): String { formatGeoJson(g) orelse panic() }

    /** The error message and path, or "ok". */
    let problem(text: String): String {
      do {
        parseGeoJson(text);
        "ok"
      } catch (e) {
        when (e) {
          is InvalidGeoJson -> e.toString();
          else -> "other error";
        }
      }
    }

    let formatProblem(g: GeoJson): String {
      do {
        formatGeoJson(g);
        "ok"
      } catch (e) {
        when (e) {
          is InvalidGeoJson -> e.toString();
          else -> "other error";
        }
      }
    }

    test("RFC 7946's examples: parsed, formatted, and parsed again") {
      for (var i = 0; i < rfcExamples.length; i += 1) {
        let once = formatted(parsed(rfcExamples[i]));
        assert(once == oneLine(rfcFormatted[i])) { "${i.toString()}: ${once}" }
        let twice = formatted(parsed(once));
        assert(twice == once) { "${i.toString()}: ${twice}" }
        // Through a tree, the same.
        let tree = geoJsonToTree(parsed(once)) orelse panic();
        let fromTree = formatted(geoJsonFromTree(tree) orelse panic());
        assert(fromTree == once) { "${i.toString()}: ${fromTree}" }
      }
    }

    test("objects hold points, latitude first") {
      let fc = parsed(rfcExamples[0]) as FeatureCollection;
      assert(fc.features.length == 3);
      let point = fc.features[0].geometry as Point;
      assert(sameLatLon(point.position.point, 0.5, 102.0));
      assert(point.position.altitude == null);
      assert(point.position.lat == 0.5 && point.position.lon == 102.0);
      let line = fc.features[1].geometry as LineString;
      assert(sameLatLon(line.positions[1].point, 1.0, 103.0));
      let polygon = fc.features[2].geometry as Polygon;
      assert(polygon.rings.length == 1 && polygon.rings[0].length == 5);
      let props = fc.features[2].properties as JsonObject;
      assert(props.propertyValueOrNull("prop0") is JsonString);
      let holes = parsed(rfcExamples[4]) as Polygon;
      assert(sameLatLon(holes.rings[1][0].point, 0.8, 100.8));
      let mp = parsed(rfcExamples[7]) as MultiPolygon;
      assert(mp.polygons.length == 2 && mp.polygons[1].length == 2);
      let gc = parsed(rfcExamples[8]) as GeometryCollection;
      assert(gc.geometries[1] is LineString);
      let f = parsed(rfcExamples[11]) as Feature;
      let box = f.bbox as BoundingBox;
      assert(box.south == -10.0 && box.west == -10.0 && box.north == 10.0 && box.east == 10.0);
      assert(box.minAltitude == null);
      assert(f.properties == null);
    }

    test("formatting what's built in Temper") {
      let here = new Position(new LatLon(51.4779, -0.0015), 46.0);
      assert(formatted(new Point(here)) == oneLine("""
        "{"type":"Point","coordinates":[-0.0015,51.4779,46.0]}
      ));
      let ring = [
        new Position(new LatLon(0.0, 0.0)), new Position(new LatLon(0.0, 1.0)),
        new Position(new LatLon(1.0, 1.0)), new Position(new LatLon(0.0, 0.0)),
      ];
      let props = parseJson("{\"name\": \"triangle\", \"sides\": 3}") orelse panic();
      let feature = new Feature(new Polygon([ring]), props as JsonObject, new JsonString("t1"),
        new BoundingBox(new LatLon(0.0, 0.0), new LatLon(1.0, 1.0)));
      assert(formatted(feature) == oneLine("""
        "{"type":"Feature","id":"t1","bbox":[0.0,0.0,1.0,1.0],"geometry":{"type":"Polygon","coordinates":[[[0.0,0.0],[1.0,0.0],[1.0,1.0],[0.0,0.0]]]},"properties":{"name":"triangle","sides":3}}
      )) { formatted(feature) }
      assert(formatted(new Feature(null, null)) == oneLine("""
        "{"type":"Feature","geometry":null,"properties":null}
      ));
      assert(formatted(new FeatureCollection([])) == oneLine("""
        "{"type":"FeatureCollection","features":[]}
      ));
    }

Numbers: one style everywhere, the shortest that reads back the same,
whatever each language's own formatting does.

    test("numbers written alike on every backend") {
      // Not yet numbers needing 17 digits, which Temper's Lua rounds to
      // 16 (see Numbers).
      let values = [
        100.0, 0.5, 0.1, -0.0, 1.0e21, 1.5e-7, 12345678.0, 123456789012.5,
        0.000123, -179.9999999999999, 1.0 / 3.0, 5.0e-324, 1.797693134862315e308, 0.000001,
      ];
      let want = [
        "100.0", "0.5", "0.1", "-0.0", "1.0e21", "1.5e-7", "12345678.0", "123456789012.5",
        "0.000123", "-179.9999999999999", "0.3333333333333333", "5.0e-324", "1.797693134862315e308", "0.000001",
      ];
      for (var i = 0; i < values.length; i += 1) {
        let text = formatted(new Point(new Position(new LatLon(0.0, values[i]))));
        let got = text.split("[")[1].split(",")[0];
        assert(got == want[i]) { "${want[i]}: ${got}" }
        assert((got.toFloat64() orelse NaN) == values[i]) { got }
      }
      // Properties' numbers too, as parsed: integers stay integers.
      let f = parsed("{\"type\":\"Feature\",\"geometry\":null,\"properties\":{\"a\":1,\"b\":1E2,\"c\":-12345678901234567890,\"d\":[0.10]}}");
      assert(formatted(f) == oneLine("""
        "{"type":"Feature","geometry":null,"properties":{"a":1,"b":100.0,"c":-12345678901234567890,"d":[0.1]}}
      )) { formatted(f) }
    }

    test("altitudes, empty geometries, and bounding boxes with altitudes") {
      let g = parsed("{\"type\":\"LineString\",\"coordinates\":[[1,2,3],[4,5]],\"bbox\":[1,2,0,4,5,3]}") as LineString;
      assert((g.positions[0].altitude ?? NaN) == 3.0 && g.positions[1].altitude == null);
      let box = g.bbox as BoundingBox;
      assert((box.minAltitude ?? NaN) == 0.0 && (box.maxAltitude ?? NaN) == 3.0);
      assert(formatted(g) == oneLine("""
        "{"type":"LineString","bbox":[1.0,2.0,0.0,4.0,5.0,3.0],"coordinates":[[1.0,2.0,3.0],[4.0,5.0]]}
      )) { formatted(g) }
      for (let t of ["MultiPoint", "LineString", "MultiLineString", "Polygon", "MultiPolygon"]) {
        let text = "{\"type\":\"${t}\",\"coordinates\":[]}";
        assert(formatted(parsed(text)) == text) { t }
      }
      assert(formatted(parsed("{\"type\":\"GeometryCollection\",\"geometries\":[]}")) == "{\"type\":\"GeometryCollection\",\"geometries\":[]}");
      // Across the antimeridian, west is past east.
      let across = parsed("{\"type\":\"Point\",\"coordinates\":[179.5,0],\"bbox\":[179,-1,-179,1]}");
      let b = across.bbox as BoundingBox;
      assert(b.west == 179.0 && b.east == -179.0);
    }

Foreign members are kept, in order, after the object's own; what they
hold is never GeoJSON, even when it looks like it (RFC 7946's
`centerline`, with an unclosed "ring" and two positions out of order,
is fine).

    test("foreign members kept as they are") {
      let text = """
        "{"title":"Example Feature","type":"Feature","id":"f2","geometry":null,"properties":{},
        " "centerline":{"type":"LineString","coordinates":[[-170,10],[170,11]]},
        " "notRing":{"type":"Polygon","coordinates":[[[0,0],[1,1]]]}, "crs": null}
      ;
      let f = parsed(text) as Feature;
      assert(f.foreignMembers.has("title") && f.foreignMembers.has("centerline") && f.foreignMembers.has("crs"));
      assert(formatted(f) == oneLine("""
        "{"type":"Feature","id":"f2","geometry":null,"properties":{},"title":"Example Feature","centerline":{"type":"LineString","coordinates":[[-170,10],[170,11]]},"notRing":{"type":"Polygon","coordinates":[[[0,0],[1,1]]]},"crs":null}
      )) { formatted(f) }
      let ids = parsed("{\"type\":\"Feature\",\"id\":7,\"geometry\":null,\"properties\":null}") as Feature;
      assert(ids.id is JsonNumeric);
      // On geometries, members such as "id" are foreign.
      let p = parsed("{\"type\":\"Point\",\"coordinates\":[1,2],\"id\":\"x\"}");
      assert(p.foreignMembers.has("id"));
    }

    test("not GeoJSON: structure") {
      let cases = [
        "[1, 2]", "not an object at $",
        "{\"coordinates\":[1,2]}", "missing type at $",
        "{\"type\":\"point\",\"coordinates\":[1,2]}", "unknown type \"point\" at $['type']",
        "{\"type\":7}", "type must be a string at $['type']",
        "{\"type\":\"Topology\"}", "unknown type \"Topology\" at $['type']",
        "{\"type\":\"Point\"}", "missing coordinates at $",
        "{\"type\":\"Point\",\"coordinates\":{}}", "coordinates must be an array at $['coordinates']",
        "{\"type\":\"Point\",\"coordinates\":[]}", "a position needs 2 or 3 numbers at $['coordinates']",
        "{\"type\":\"Point\",\"coordinates\":[1]}", "a position needs 2 or 3 numbers at $['coordinates']",
        "{\"type\":\"Point\",\"coordinates\":[1,2,3,4]}", "a position needs 2 or 3 numbers at $['coordinates']",
        "{\"type\":\"Point\",\"coordinates\":[1,\"2\"]}", "not a number at $['coordinates'][1]",
        "{\"type\":\"Point\",\"coordinates\":[1,1e400]}", "not a finite number at $['coordinates'][1]",
        "{\"type\":\"Point\",\"coordinates\":[0,90.5]}", "latitude must be in [-90, 90] at $['coordinates'][1]",
        "{\"type\":\"MultiPoint\",\"coordinates\":[[1,2],3]}", "a position must be an array at $['coordinates'][1]",
        "{\"type\":\"LineString\",\"coordinates\":[[1,2]]}", "a line string needs 2 or more positions at $['coordinates']",
        "{\"type\":\"MultiLineString\",\"coordinates\":[[[1,2],[3,4]],[[1,2]]]}", "a line string needs 2 or more positions at $['coordinates'][1]",
        "{\"type\":\"Polygon\",\"coordinates\":[[[0,0],[1,0],[0,0]]]}", "a linear ring needs 4 or more positions at $['coordinates'][0]",
        "{\"type\":\"Polygon\",\"coordinates\":[[[0,0],[1,0],[1,1],[0,1]]]}", "a linear ring must end where it starts at $['coordinates'][0]",
        "{\"type\":\"Polygon\",\"coordinates\":[[[0,0,1],[1,0],[1,1],[0,0,2]]]}", "a linear ring must end where it starts at $['coordinates'][0]",
        "{\"type\":\"Polygon\",\"coordinates\":[[[0,0],[1,0],[1,1],[0,0]],[]]}", "a linear ring needs 4 or more positions at $['coordinates'][1]",
        "{\"type\":\"MultiPolygon\",\"coordinates\":[[[[0,0],[1,0],[1,1],[0,1]]]]}", "a linear ring must end where it starts at $['coordinates'][0][0]",
        "{\"type\":\"GeometryCollection\"}", "missing geometries at $",
        "{\"type\":\"GeometryCollection\",\"geometries\":[{\"type\":\"Feature\",\"geometry\":null,\"properties\":null}]}", "not a geometry at $['geometries'][0]",
        "{\"type\":\"Feature\",\"properties\":null}", "missing geometry at $",
        "{\"type\":\"Feature\",\"geometry\":null}", "missing properties at $",
        "{\"type\":\"Feature\",\"geometry\":null,\"properties\":[]}", "properties must be an object or null at $['properties']",
        "{\"type\":\"Feature\",\"geometry\":{\"type\":\"Feature\",\"geometry\":null,\"properties\":null},\"properties\":null}", "not a geometry at $['geometry']",
        "{\"type\":\"Feature\",\"geometry\":null,\"properties\":null,\"id\":true}", "id must be a string or a number at $['id']",
        "{\"type\":\"FeatureCollection\"}", "missing features at $",
        "{\"type\":\"FeatureCollection\",\"features\":[{\"type\":\"Point\",\"coordinates\":[1,2]}]}", "not a feature at $['features'][0]",
        "{\"type\":\"FeatureCollection\",\"features\":[{\"type\":\"Feature\",\"geometry\":{\"type\":\"Point\",\"coordinates\":[1,200,0,0]},\"properties\":null}]}", "a position needs 2 or 3 numbers at $['features'][0]['geometry']['coordinates']",
        "{\"type\":\"Point\",\"coordinates\":[1,2],\"type\":\"Point\"}", "duplicate member \"type\" at $",
        "{\"type\":\"Point\",\"coordinates\":[1,2],\"x\":1,\"x\":2}", "duplicate member \"x\" at $",
        "{\"type\":\"Point\",\"coordinates\":[1,2],\"properties\":{}}", "a geometry can't have properties at $",
        "{\"type\":\"Point\",\"coordinates\":[1,2],\"geometries\":[]}", "a Point can't have geometries at $",
        "{\"type\":\"GeometryCollection\",\"geometries\":[],\"coordinates\":[]}", "a GeometryCollection can't have coordinates at $",
        "{\"type\":\"Feature\",\"geometry\":null,\"properties\":null,\"features\":[]}", "a feature can't have features at $",
        "{\"type\":\"Feature\",\"geometry\":null,\"properties\":null,\"coordinates\":[]}", "a feature can't have coordinates at $",
        "{\"type\":\"FeatureCollection\",\"features\":[],\"geometry\":null}", "a feature collection can't have geometry at $",
        "{\"type\":\"Point\", \"coordinates\": [1, 2]", "invalid JSON: Expected '}', but got end-of-file",
      ];
      for (var i = 0; i < cases.length; i += 2) {
        let got = problem(cases[i]);
        assert(got == cases[i + 1]) { "${cases[i]}: ${got}" }
      }
    }

    test("not GeoJSON: bounding boxes") {
      let cases = [
        "[0,0,1,1]", "ok",
        "[0,0,1]", "a bounding box needs 4 or 6 numbers at $['bbox']",
        "[0,0,0,1,1,1,1,1]", "a bounding box needs 4 or 6 numbers at $['bbox']",
        "{}", "bbox must be an array at $['bbox']",
        "[0,0,\"1\",1]", "not a number at $['bbox'][2]",
        "[0,1,1,0]", "a bounding box's south must not be north of its north at $['bbox']",
        "[0,-91,1,1]", "latitude must be in [-90, 90] at $['bbox'][1]",
        "[0,0,0,1,1,1]", "a bounding box with altitudes needs positions with altitudes at $['bbox']",
      ];
      for (var i = 0; i < cases.length; i += 2) {
        let got = problem("{\"type\":\"MultiPoint\",\"coordinates\":[[0,0],[1,1]],\"bbox\":${cases[i]}}");
        assert(got == cases[i + 1]) { "${cases[i]}: ${got}" }
      }
      assert(problem("{\"type\":\"Point\",\"coordinates\":[0,0,5],\"bbox\":[0,0,1,1]}") == "a bounding box without altitudes needs positions without at $['bbox']");
      assert(problem("{\"type\":\"Point\",\"coordinates\":[0,0,5],\"bbox\":[0,0,9,1,1,1]}") == "a bounding box's lowest altitude must not be above its highest at $['bbox']");
      // With no positions, or some of each, either is fine.
      assert(problem("{\"type\":\"Feature\",\"geometry\":null,\"properties\":null,\"bbox\":[0,0,0,1,1,1]}") == "ok");
      assert(problem("{\"type\":\"MultiPoint\",\"coordinates\":[[0,0,1],[1,1]],\"bbox\":[0,0,1,1]}") == "ok");
      assert(problem("{\"type\":\"MultiPoint\",\"coordinates\":[[0,0,1],[1,1]],\"bbox\":[0,0,0,1,1,1]}") == "ok");
      // Collections count what they hold.
      assert(problem("{\"type\":\"FeatureCollection\",\"features\":[{\"type\":\"Feature\",\"geometry\":{\"type\":\"Point\",\"coordinates\":[0,0,5]},\"properties\":null}],\"bbox\":[0,0,1,1]}") == "a bounding box without altitudes needs positions without at $['bbox']");
    }

    test("formatting checks objects first") {
      let p = new Position(new LatLon(0.0, 0.0));
      let q = new Position(new LatLon(1.0, 1.0));
      assert(formatProblem(new Point(new Position(new LatLon(91.0, 0.0)))) == "latitude must be in [-90, 90] at $['coordinates'][1]");
      assert(formatProblem(new Point(new Position(new LatLon(0.0, NaN)))) == "not a finite number at $['coordinates'][0]");
      assert(formatProblem(new Point(new Position(new LatLon(0.0, 0.0), Infinity))) == "not a finite number at $['coordinates'][2]");
      assert(formatProblem(new LineString([p])) == "a line string needs 2 or more positions at $['coordinates']");
      assert(formatProblem(new Polygon([[p, q, p]])) == "a linear ring needs 4 or more positions at $['coordinates'][0]");
      assert(formatProblem(new MultiPolygon([[[p, q, new Position(new LatLon(1.0, 0.0)), q]]])) == "a linear ring must end where it starts at $['coordinates'][0][0]");
      assert(formatProblem(new Feature(null, null, new JsonNull())) == "id must be a string or a number at $['id']");
      assert(formatProblem(new FeatureCollection([new Feature(new LineString([p]), null)])) == "a line string needs 2 or more positions at $['features'][0]['geometry']['coordinates']");
      assert(formatProblem(new Point(p, new BoundingBox(new LatLon(0.0, 0.0), new LatLon(1.0, 1.0), 0.0, null))) == "a bounding box needs both altitudes or neither at $['bbox']");
      // Foreign members can't be GeoJSON's own.
      let mb = new MapBuilder<String, JsonSyntaxTree>();
      mb["coordinates"] = new JsonNull();
      assert(formatProblem(new Point(p, null, mb.toMap())) == "foreign member \"coordinates\" is GeoJSON's own at $");
    }

    test("winding: reported, and fixed on request") {
      // RFC 7946's examples follow the right-hand rule.
      for (let text of rfcExamples) {
        assert(geoJsonWindingProblems(parsed(text)).length == 0) { text }
      }
      let cw = "[[0,0],[0,1],[1,1],[1,0],[0,0]]";
      let ccwHole = "[[0.2,0.2],[0.8,0.2],[0.8,0.8],[0.2,0.2]]";
      let text = "{\"type\":\"FeatureCollection\",\"features\":[{\"type\":\"Feature\",\"geometry\":{\"type\":\"GeometryCollection\",\"geometries\":[{\"type\":\"Polygon\",\"coordinates\":[${cw},${ccwHole}]},{\"type\":\"MultiPolygon\",\"coordinates\":[[${cw}]]}]},\"properties\":null}]}";
      let g = parsed(text);
      let problems = geoJsonWindingProblems(g).join(" ") { s => s };
      assert(problems == "$['features'][0]['geometry']['geometries'][0]['coordinates'][0] $['features'][0]['geometry']['geometries'][0]['coordinates'][1] $['features'][0]['geometry']['geometries'][1]['coordinates'][0][0]") { problems }
      let fixed = rewindGeoJson(g);
      assert(geoJsonWindingProblems(fixed).length == 0);
      let ring = (((fixed as FeatureCollection).features[0].geometry as GeometryCollection).geometries[0] as Polygon).rings[0];
      assert(sameLatLon(ring[1].point, 0.0, 1.0)) { formatted(fixed) }
      // Rewinding twice changes nothing more; flat rings aren't listed.
      assert(formatted(rewindGeoJson(fixed)) == formatted(fixed));
      let flat = parsed("{\"type\":\"Polygon\",\"coordinates\":[[[0,0],[1,1],[2,2],[0,0]]]}");
      assert(geoJsonWindingProblems(flat).length == 0);
    }


Rings near or on a line wind exactly as their signed area says, in
exact arithmetic (see orientation.temper.md); cases from
scripts/orientation.py (orientation-cases.temper.md).

    test("winding within rounding of a line") {
      // On the line y = 3x, exactly, though the differences round.
      let xs = [1234.5000000000064, 3.051757812500007e-5, 0.7500000000000018, 98.76562500000034];
      let flat = new ListBuilder<Position>();
      for (let x of xs) { flat.add(new Position(new LatLon(3.0 * x, x))); }
      flat.add(flat[0]);
      assert(planarAreaSign(flat.toList()) == 0);
      assert(geoJsonWindingProblems(new Polygon([flat.toList()])).length == 0);
      let failures = new ListBuilder<String>();
      var count = 0;
      for (let line of windCaseText.split("\n")) {
        let v = line.split(" ");
        if (v[0] != "wind") { continue; }
        let want = v[1].toInt32() orelse panic();
        let ring = new ListBuilder<Position>();
        for (var i = 2; i + 1 < v.length; i += 2) {
          ring.add(new Position(new LatLon(v[i].toFloat64() orelse panic(), v[i + 1].toFloat64() orelse panic())));
        }
        let r = ring.toList();
        count += 1;
        if (planarAreaSign(r) != want || windsWrong(r, true) != (want < 0) || windsWrong(r, false) != (want > 0)) {
          failures.add("${line}: ${planarAreaSign(r).toString()}");
        }
      }
      assert(count >= 90) { count.toString() }
      let shown = failures.toList().slice(0, failures.length.min(5)).join("; ") { (s: String): String => s };
      assert(failures.length == 0) { "${failures.length.toString()} failures: ${shown}" }
    }

    test("holes inside their exterior ring") {
      for (let text of rfcExamples) {
        assert(geoJsonHoleProblems(parsed(text)).length == 0) { text }
      }
      let holed = fn (exterior: String, hole: String): Int {
        geoJsonHoleProblems(parsed("{\"type\":\"Polygon\",\"coordinates\":[${exterior},${hole}]}")).length
      };
      let square = "[[0,0],[10,0],[10,10],[0,10],[0,0]]";
      assert(holed(square, "[[2,2],[2,4],[4,4],[4,2],[2,2]]") == 0);
      assert(holed(square, "[[20,20],[20,21],[21,21],[20,20]]") == 1);
      assert(holed(square, "[[8,8],[12,8],[12,9],[8,8]]") == 1);
      // Touching at a corner, along a side, or all along the ring: inside.
      assert(holed(square, "[[0,0],[2,1],[1,2],[0,0]]") == 0);
      assert(holed(square, "[[0,2],[0,4],[2,3],[0,2]]") == 0);
      assert(holed(square, square) == 0);
      // A U, with a hole across its gap: its vertices are in the arms,
      // or on their sides, but its edges cross the gap.
      let u = "[[0,0],[10,0],[10,10],[7,10],[7,3],[3,3],[3,10],[0,10],[0,0]]";
      assert(holed(u, "[[1,5],[9,5],[9,6],[1,5]]") == 1);
      assert(holed(u, "[[3,8],[7,8],[7,9],[3,8]]") == 1);
      assert(holed(u, "[[1,1],[9,1],[9,2],[1,1]]") == 0);
      // Along the gap's floor, and through its corners: on the boundary.
      assert(holed(u, "[[1,3],[9,3],[9,1],[1,1],[1,3]]") == 0);
      // A vertex in the gap, and edges across its mouth.
      assert(holed(u, "[[1,1],[5,5],[9,1],[1,1]]") == 1);
      assert(holed(u, "[[1,10],[9,10],[9,9],[1,9],[1,10]]") == 1);
      // A V-shaped notch whose tip touches an edge: inside.
      assert(holed("[[0,0],[6,0],[6,6],[4,6],[3,3],[2,6],[0,6],[0,0]]", "[[1,3],[5,3],[3,1],[1,3]]") == 0);
      let g = parsed("{\"type\":\"MultiPolygon\",\"coordinates\":[[${square}],[${square},[[2,2],[2,4],[4,4],[2,2]],[[11,2],[11,4],[14,4],[11,2]]]]}");
      let problems = geoJsonHoleProblems(g).join(" ") { s => s };
      assert(problems == "$['coordinates'][1][2]") { problems }

      let failures = new ListBuilder<String>();
      var want = -1;
      var rings = new ListBuilder<List<Position>>();
      var count = 0;
      for (let line of nearEdgeCaseText.split("\n")) {
        let v = line.split(" ");
        if (v[0] == "holes") {
          want = v[1].toInt32() orelse panic();
          rings = new ListBuilder<List<Position>>();
        } else if (v[0] == "ring" && want >= 0) {
          let ring = new ListBuilder<Position>();
          for (var i = 1; i + 1 < v.length; i += 2) {
            ring.add(new Position(new LatLon(v[i].toFloat64() orelse panic(), v[i + 1].toFloat64() orelse panic())));
          }
          rings.add(ring.toList());
          if (rings.length == 2) {
            count += 1;
            let got = geoJsonHoleProblems(new Polygon(rings.toList())).length;
            if (got != want) { failures.add("${line}: ${got.toString()}, not ${want.toString()}"); }
          }
        }
      }
      assert(count >= 60) { count.toString() }
      let shown = failures.toList().slice(0, failures.length.min(5)).join("; ") { (s: String): String => s };
      assert(failures.length == 0) { "${failures.length.toString()} failures: ${shown}" }
    }
