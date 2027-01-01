// @ts-check
// Geodessa's measurements for the page (app.js and shapes.js) and, the
// same way, in Node for the build (playground-node.mjs), which checks what
// `geo` gives here against the tour's transcript in every language.
//
// `geo` is the tour's program, line for line: the page shows its lines
// beside the globe, and the build runs it on the tour's command lines, on
// WGS84 as the tour does. The measurements take any ellipsoid.

/**
 * Geodessa's JavaScript build, as the page's import map loads it.
 *
 * @typedef {Record<string, any>} Geodessa
 */

/** @typedef {{ lat: number, lon: number }} Point */

/**
 * What `geo` printed, and its exit status.
 *
 * @typedef {{ stdout: string, stderr: string, status: number }} Run
 */

export const USAGE = "usage: geo FROM TO | geo --area POINT POINT POINT... | geo --geojson GEOJSON POINT | geo --simplify METERS GEOJSON | geo --clip SOUTHWEST NORTHEAST GEOJSON\n";

/**
 * A number to so many decimals, as each tour formats it.
 *
 * @param {number} x
 * @param {number} digits
 */
export function fixed(x, digits) {
  return x.toFixed(digits);
}

/**
 * A number with its sign, plus or minus.
 *
 * @param {number} x
 * @param {number} digits
 */
function signed(x, digits) {
  return (x >= 0 ? "+" : "") + x.toFixed(digits);
}

/**
 * A point as degrees, minutes, and seconds, to a tenth of a second.
 *
 * @param {Geodessa} g
 * @param {Point} point
 */
export function dms(g, point) {
  return `${g.formatLatitude(point.lat, g.dmsSeconds, 1)} ${g.formatLongitude(point.lon, g.dmsSeconds, 1)}`;
}

/**
 * Parses a coordinate string, as the tour does, giving the point, or why
 * and where it isn't one.
 *
 * @param {Geodessa} g
 * @param {string} text
 * @returns {{ point: Point } | { error: { message: string, position: number } }}
 */
export function parse(g, text) {
  try {
    return { point: g.parseLatLon(text) };
  } catch (error) {
    if (!(error instanceof g.InvalidCoordinate)) throw error;
    const { message, position } = /** @type {{ message: string, position: number }} */ (error);
    return { error: { message, position } };
  }
}

/**
 * What the tour prints for a coordinate string it can't read.
 *
 * @param {string} text
 * @param {{ message: string, position: number }} error
 */
export function parseError(text, error) {
  return `geo: ${error.message}\n  ${text}\n  ${" ".repeat(error.position)}^\n`;
}

/**
 * The geodesic, the rhumb line, and a sphere's great circle between two
 * points on an ellipsoid: their numbers, and the tour's lines for them.
 *
 * @param {Geodessa} g
 * @param {any} ellipsoid
 * @param {Point} start
 * @param {Point} end
 */
export function inverse(g, ellipsoid, start, end) {
  const line = ellipsoid.geodesic().inverse(start, end);
  const rhumb = ellipsoid.rhumb().inverse(start, end);
  const sphere = new g.Sphere(ellipsoid.meanRadius).distance(start, end);
  const difference = ((sphere - line.s12) / line.s12) * 100;
  const lines = [
    `from      ${dms(g, start)}`,
    `to        ${dms(g, end)}`,
    `geodesic  ${fixed(line.s12, 3)} m, azimuth ${fixed(line.azi1, 5)}° to ${fixed(line.azi2, 5)}°`,
    `rhumb     ${fixed(rhumb.s12, 3)} m, azimuth ${fixed(rhumb.azi12, 5)}°`,
    `sphere    ${fixed(sphere, 3)} m, ${signed(difference, 3)}%`,
  ];
  return { line, rhumb, sphere, difference, lines };
}

/**
 * A polygon's area and perimeter on an ellipsoid, its edges geodesics,
 * and the tour's lines for them.
 *
 * @param {Geodessa} g
 * @param {any} ellipsoid
 * @param {Point[]} points
 */
export function area(g, ellipsoid, points) {
  const polygon = ellipsoid.geodesic().polygonArea(points);
  const lines = [
    `area      ${fixed(polygon.area / 1e6, 3)} km²`,
    `perimeter ${fixed(polygon.perimeter / 1e3, 3)} km, ${polygon.count} points`,
  ];
  return { polygon, lines };
}

/**
 * A GeoJSON feature collection's bounding box, across the antimeridian
 * when that's narrower, and where a point is in each feature's polygons,
 * their edges straight in longitude and latitude, as GeoJSON's are: the
 * tour's lines, or why the text isn't one.
 *
 * @param {Geodessa} g
 * @param {string} text
 * @param {Point} point
 * @returns {{ lines: string[] } | { error: string }}
 */
export function geojson(g, text, point) {
  let collection;
  try {
    collection = g.parseGeoJson(text);
  } catch (error) {
    if (!(error instanceof g.InvalidGeoJson)) throw error;
    return { error: `geo: ${String(error)}\n` };
  }
  if (!(collection instanceof g.FeatureCollection)) return { error: "geo: not a feature collection\n" };
  const box = g.geoJsonBounds(collection, g.planarEdges, true);
  const lines = [box ? `bbox      ${dms(g, box.southWest)} to ${dms(g, box.northEast)}` : "bbox      none"];
  collection.features.forEach((/** @type {any} */ feature, /** @type {number} */ i) => {
    const shape = feature.geometry;
    const inArea = shape instanceof g.Polygon || shape instanceof g.MultiPolygon;
    lines.push(`feature ${i} ${inArea ? String(shape.locate(point, g.planarEdges)) : "not an area"}`);
  });
  return { lines };
}

/**
 * GeoJSON simplified, dropping positions within so many meters of the
 * geodesics that replace them, on WGS84.
 *
 * @param {Geodessa} g
 * @param {any} shape
 * @param {number} tolerance
 */
export function simplify(g, shape, tolerance) {
  return g.simplifyGeoJson(shape, tolerance, new g.GeodesicEdgeModel(g.wgs84.geodesic()));
}

/**
 * GeoJSON clipped to a box, its edges straight in longitude and
 * latitude, as GeoJSON's are.
 *
 * @param {Geodessa} g
 * @param {any} shape
 * @param {Point} southWest
 * @param {Point} northEast
 */
export function clip(g, shape, southWest, northEast) {
  return g.clipGeoJson(shape, new g.BoundingBox(southWest, northEast), g.planarEdges);
}

/**
 * GeoJSON text, read and changed, as the tour's `--simplify` and
 * `--clip` do: the new shape, or what's wrong, as the tour says it.
 *
 * @param {Geodessa} g
 * @param {string} text
 * @param {(shape: any) => any} change
 * @returns {{ shape: any } | { error: string }}
 */
export function reshape(g, text, change) {
  try {
    return { shape: change(g.parseGeoJson(text)) };
  } catch (error) {
    if (!(error instanceof g.InvalidGeoJson || error instanceof g.InvalidTolerance || error instanceof g.InvalidClip)) {
      throw error;
    }
    return { error: `geo: ${String(error)}\n` };
  }
}

/**
 * The paths to draw between two points: the geodesic, the rhumb line, and
 * the great circle of the sphere of the same mean radius, each as points
 * along the way, ends included.
 *
 * @param {Geodessa} g
 * @param {any} ellipsoid
 * @param {Point} start
 * @param {Point} end
 * @param {number} count
 * @returns {{ geodesic: Point[], rhumb: Point[], sphere: Point[] }}
 */
export function paths(g, ellipsoid, start, end, count) {
  const sphere = g.Ellipsoid.sphere(ellipsoid.meanRadius);
  return {
    geodesic: [...ellipsoid.geodesic().waypoints(start, end, count)],
    rhumb: [...ellipsoid.rhumb().waypoints(start, end, count)],
    sphere: [...sphere.geodesic().waypoints(start, end, count)],
  };
}

/**
 * The tour's `geo`, run with these arguments, on WGS84: what it prints,
 * and its exit status.
 *
 * @param {Geodessa} g
 * @param {string[]} args
 * @returns {Run}
 */
export function geo(g, args) {
  const isArea = args[0] === "--area";
  const isGeoJson = args[0] === "--geojson";
  const isSimplify = args[0] === "--simplify";
  const isClip = args[0] === "--clip";
  // How many arguments each option takes, with the option.
  const wanted = { "--geojson": 3, "--simplify": 3, "--clip": 4 }[args[0]];
  const texts = isGeoJson ? args.slice(2) : isClip ? args.slice(1, 3) : isSimplify ? [] : isArea ? args.slice(1) : args;
  const fits = wanted ? args.length === wanted : isArea ? texts.length >= 3 : texts.length === 2;
  if (!fits) return { stdout: "", stderr: USAGE, status: 2 };
  /** @type {Point[]} */
  const points = [];
  for (const text of texts) {
    const parsed = parse(g, text);
    if ("error" in parsed) return { stdout: "", stderr: parseError(text, parsed.error), status: 2 };
    points.push(parsed.point);
  }
  if (isGeoJson) {
    const found = geojson(g, args[1], points[0]);
    if ("error" in found) return { stdout: "", stderr: found.error, status: 2 };
    return { stdout: found.lines.map((line) => `${line}\n`).join(""), stderr: "", status: 0 };
  }
  if (isSimplify || isClip) {
    // A tolerance that isn't a number is NaN, which simplification refuses.
    const tolerance = isSimplify && args[1].trim() ? Number(args[1]) : NaN;
    const found = reshape(g, args[args.length - 1], (shape) =>
      isSimplify ? simplify(g, shape, tolerance) : clip(g, shape, points[0], points[1]),
    );
    if ("error" in found) return { stdout: "", stderr: found.error, status: 2 };
    return { stdout: `${g.formatGeoJson(found.shape)}\n`, stderr: "", status: 0 };
  }
  const lines = isArea ? area(g, g.wgs84, points).lines : inverse(g, g.wgs84, points[0], points[1]).lines;
  return { stdout: lines.map((line) => `${line}\n`).join(""), stderr: "", status: 0 };
}
