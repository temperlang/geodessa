// A tour of Geodessa, from JavaScript: `geo`, a small command that
// measures the Earth.
//
// Given two points, as coordinate strings, it prints the geodesic between
// them (the shortest path on the WGS84 ellipsoid), the rhumb line (one
// heading all the way), and the great circle on a sphere of the same mean
// radius, for comparison. Given `--area` and three or more points, it
// prints the area and perimeter of the polygon they make, with geodesic
// edges.
// Given `--geojson`, a GeoJSON feature collection, and a point, it
// prints the collection's bounding box, and where the point is in each
// feature's polygons. Given `--simplify`, a tolerance in meters, and
// GeoJSON, it prints the GeoJSON simplified within that tolerance along
// the ground; given `--clip`, a box's south-west and north-east corners,
// and GeoJSON, the part of the GeoJSON in the box.
//
// The same program exists for each language Geodessa supports, and they
// all print the same text for the same arguments. See demos/README.md for
// how to run them.

import process from "node:process";
import {
  BoundingBox,
  FeatureCollection,
  GeodesicEdgeModel,
  InvalidClip,
  InvalidCoordinate,
  InvalidGeoJson,
  InvalidTolerance,
  MultiPolygon,
  Polygon,
  Sphere,
  clipGeoJson,
  dmsSeconds,
  formatGeoJson,
  formatLatitude,
  formatLongitude,
  geoJsonBounds,
  parseGeoJson,
  parseLatLon,
  planarEdges,
  simplifyGeoJson,
  wgs84,
} from "geodessa";

const usage = "usage: geo FROM TO | geo --area POINT POINT POINT... | geo --geojson GEOJSON POINT | geo --simplify METERS GEOJSON | geo --clip SOUTHWEST NORTHEAST GEOJSON\n";

// A point as degrees, minutes, and seconds, to a tenth of a second.
function dms(point) {
  return `${formatLatitude(point.lat, dmsSeconds, 1)} ${formatLongitude(point.lon, dmsSeconds, 1)}`;
}

// A number with its sign, plus or minus.
function signed(x, digits) {
  return (x >= 0 ? "+" : "") + x.toFixed(digits);
}

function main() {
  const args = process.argv.slice(2);
  const area = args[0] === "--area";
  const geojson = args[0] === "--geojson";
  const simplify = args[0] === "--simplify";
  const clip = args[0] === "--clip";
  const texts = geojson ? args.slice(2) : clip ? args.slice(1, 3) : simplify ? [] : area ? args.slice(1) : args;
  // How many arguments each option takes, with the option.
  const wanted = { "--geojson": 3, "--simplify": 3, "--clip": 4 }[args[0]];
  if (wanted ? args.length !== wanted : area ? texts.length < 3 : texts.length !== 2) {
    process.stderr.write(usage);
    return 2;
  }

  // snippet: parse
  // Coordinate strings in any common form: decimal degrees, degrees and
  // minutes, or degrees, minutes, and seconds, with hemisphere letters or
  // signs. A mistake says why and where, in code points.
  const points = [];
  for (const text of texts) {
    try {
      points.push(parseLatLon(text));
    } catch (error) {
      if (!(error instanceof InvalidCoordinate)) throw error;
      process.stderr.write(`geo: ${error.message}\n  ${text}\n  ${" ".repeat(error.position)}^\n`);
      return 2;
    }
  }
  // end snippet

  if (geojson) {
    // snippet: geojson
    // GeoJSON, checked by RFC 7946's rules, with the path of any problem;
    // its bounding box, across the antimeridian when that's narrower; and
    // where the point is in each feature's polygons, their edges straight
    // in longitude and latitude, as GeoJSON's are.
    let collection;
    try {
      collection = parseGeoJson(args[1]);
    } catch (error) {
      if (!(error instanceof InvalidGeoJson)) throw error;
      process.stderr.write(`geo: ${error.toString()}\n`);
      return 2;
    }
    if (!(collection instanceof FeatureCollection)) {
      process.stderr.write("geo: not a feature collection\n");
      return 2;
    }
    const box = geoJsonBounds(collection, planarEdges, true);
    console.log(box ? `bbox      ${dms(box.southWest)} to ${dms(box.northEast)}` : "bbox      none");
    collection.features.forEach((feature, i) => {
      const shape = feature.geometry;
      const inArea = shape instanceof Polygon || shape instanceof MultiPolygon;
      console.log(`feature ${i} ${inArea ? shape.locate(points[0], planarEdges).toString() : "not an area"}`);
    });
    // end snippet
    return 0;
  }

  if (simplify || clip) {
    // A tolerance that isn't a number is NaN, which simplification refuses.
    const tolerance = simplify && args[1].trim() ? Number(args[1]) : NaN;
    // snippet: simplify
    // GeoJSON simplified, dropping positions within so many meters of the
    // geodesics that replace them, or clipped to a box, its edges straight
    // in longitude and latitude, as GeoJSON's are.
    let shape;
    try {
      shape = parseGeoJson(args.at(-1));
      shape = simplify
        ? simplifyGeoJson(shape, tolerance, new GeodesicEdgeModel(wgs84.geodesic()))
        : clipGeoJson(shape, new BoundingBox(points[0], points[1]), planarEdges);
    } catch (error) {
      if (!(error instanceof InvalidGeoJson || error instanceof InvalidTolerance || error instanceof InvalidClip)) throw error;
      process.stderr.write(`geo: ${error.toString()}\n`);
      return 2;
    }
    console.log(formatGeoJson(shape));
    // end snippet
    return 0;
  }

  const geod = wgs84.geodesic();
  if (area) {
    // snippet: area
    // A polygon's area and perimeter, its edges geodesics;
    // counterclockwise is positive.
    const polygon = geod.polygonArea(points);
    console.log(`area      ${(polygon.area / 1e6).toFixed(3)} km²`);
    console.log(`perimeter ${(polygon.perimeter / 1e3).toFixed(3)} km, ${polygon.count} points`);
    // end snippet
    return 0;
  }

  // snippet: inverse
  // The geodesic, the rhumb line, and a sphere's great circle, from
  // one point to the other: distances in meters, azimuths in degrees
  // clockwise from north.
  const [start, end] = points;
  const line = geod.inverse(start, end);
  const rhumb = wgs84.rhumb().inverse(start, end);
  const sphere = new Sphere(wgs84.meanRadius).distance(start, end);
  console.log(`from      ${dms(start)}`);
  console.log(`to        ${dms(end)}`);
  console.log(`geodesic  ${line.s12.toFixed(3)} m, azimuth ${line.azi1.toFixed(5)}° to ${line.azi2.toFixed(5)}°`);
  console.log(`rhumb     ${rhumb.s12.toFixed(3)} m, azimuth ${rhumb.azi12.toFixed(5)}°`);
  console.log(`sphere    ${sphere.toFixed(3)} m, ${signed(((sphere - line.s12) / line.s12) * 100, 3)}%`);
  // end snippet
  return 0;
}

process.exitCode = main();
