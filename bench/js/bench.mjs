// Times geodesic inverse problems in JavaScript: Geodessa and
// GeographicLib's own JavaScript (geographiclib-geodesic), each with
// every output and with only the distance and azimuths (GeographicLib's
// default). Run by
// scripts/bench.py; see ../README.md.
//
//     node --preserve-symlinks bench.mjs INPUTS SAMPLE_SECONDS SAMPLES

import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { GeodesicOutputs, LatLon, wgs84 } from "geodessa";

const require = createRequire(import.meta.url);
const { Geodesic } = require("geographiclib-geodesic");

const [inputs, sampleSeconds, samples] = process.argv.slice(2);
const problems = readFileSync(inputs, "utf8").trim().split("\n").map((line) => line.split(" ").map(Number));

// Geodessa takes points, which callers hold, so they're made once.
const points = problems.map((p) => [new LatLon(p[0], p[1]), new LatLon(p[2], p[3])]);
const geodessa = wgs84.geodesic();
const some = geodessa.withOutputs(GeodesicOutputs.new({ distance: true, azimuths: true }));
const glib = Geodesic.WGS84;
const libraries = [
  ["geodessa", points, (p) => geodessa.inverse(p[0], p[1]).s12],
  ["geodessa (distance and azimuths)", points, (p) => some.inverse(p[0], p[1]).s12],
  ["geographiclib (all outputs)", problems, (p) => glib.Inverse(p[0], p[1], p[2], p[3], Geodesic.ALL).s12],
  ["geographiclib (default outputs)", problems, (p) => glib.Inverse(p[0], p[1], p[2], p[3]).s12],
];

function pass(inputs, run) {
  let sum = 0;
  for (const p of inputs) sum += run(p);
  return sum;
}

// Runs passes for at least `seconds`; inverse problems per second.
function sample(inputs, run, seconds) {
  const start = process.hrtime.bigint();
  let n = 0;
  let elapsed = 0;
  do {
    pass(inputs, run);
    n += inputs.length;
    elapsed = Number(process.hrtime.bigint() - start) / 1e9;
  } while (elapsed < seconds);
  return n / elapsed;
}

for (const [name, inputs, run] of libraries) {
  const checksum = pass(inputs, run);
  // A second for the JIT.
  sample(inputs, run, 1.0);
  const rates = [];
  for (let i = 0; i < Number(samples); i++) rates.push(sample(inputs, run, Number(sampleSeconds)));
  console.log(`${name}\t${checksum}\t${rates.map((r) => r.toFixed(1)).join(",")}`);
}
