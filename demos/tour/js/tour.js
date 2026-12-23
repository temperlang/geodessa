// A tour of Geodessa, from JavaScript: `geo`, a small command that
// measures the Earth.
//
// Given two points, as coordinate strings, it prints the geodesic between
// them (the shortest path on the WGS84 ellipsoid), the rhumb line (one
// heading all the way), and the great circle on a sphere of the same mean
// radius, for comparison. Given `--area` and three or more points, it
// prints the area and perimeter of the polygon they make, with geodesic
// edges.
//
// The same program exists for each language Geodessa supports, and they
// all print the same text for the same arguments. See demos/README.md for
// how to run them.

import process from "node:process";
import { InvalidCoordinate, Sphere, dmsSeconds, formatLatitude, formatLongitude, parseLatLon, wgs84 } from "geodessa";

const usage = "usage: geo FROM TO | geo --area POINT POINT POINT...\n";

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
  const texts = area ? args.slice(1) : args;
  if (area ? texts.length < 3 : texts.length !== 2) {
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
