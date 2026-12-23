// Times geodesic inverse problems in JavaScript: Geodessa, and
// GeographicLib's own JavaScript (geographiclib-geodesic) with every
// output, as Geodessa computes, and with its default outputs. Run by
// scripts/bench.py; see ../README.md.
//
//     node --preserve-symlinks bench.mjs INPUTS SAMPLE_SECONDS SAMPLES

import { readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { wgs84 } from "geodessa";

const require = createRequire(import.meta.url);
const { Geodesic } = require("geographiclib-geodesic");

const [inputs, sampleSeconds, samples] = process.argv.slice(2);
const problems = readFileSync(inputs, "utf8").trim().split("\n").map((line) => line.split(" ").map(Number));

const geodessa = wgs84.geodesic();
const glib = Geodesic.WGS84;
const libraries = [
  ["geodessa", (p) => geodessa.inverse(p[0], p[1], p[2], p[3]).s12],
  ["geographiclib (all outputs)", (p) => glib.Inverse(p[0], p[1], p[2], p[3], Geodesic.ALL).s12],
  ["geographiclib (default outputs)", (p) => glib.Inverse(p[0], p[1], p[2], p[3]).s12],
];

function pass(run) {
  let sum = 0;
  for (const p of problems) sum += run(p);
  return sum;
}

// Runs passes for at least `seconds`; inverse problems per second.
function sample(run, seconds) {
  const start = process.hrtime.bigint();
  let n = 0;
  let elapsed = 0;
  do {
    pass(run);
    n += problems.length;
    elapsed = Number(process.hrtime.bigint() - start) / 1e9;
  } while (elapsed < seconds);
  return n / elapsed;
}

for (const [name, run] of libraries) {
  const checksum = pass(run);
  // A second for the JIT.
  sample(run, 1.0);
  const rates = [];
  for (let i = 0; i < Number(samples); i++) rates.push(sample(run, Number(sampleSeconds)));
  console.log(`${name}\t${checksum}\t${rates.map((r) => r.toFixed(1)).join(",")}`);
}
