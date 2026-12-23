// Coordinate string cases, from GeographicLib's own DMS code.
//
//     npm ci --prefix scripts/js
//     node scripts/js/dms.mjs
//
// Writes src/dms-cases.temper.md: angles formatted, and strings parsed,
// by GeographicLib's JavaScript DMS (the npm package geographiclib-dms,
// Charles Karney, MIT; a dev-only reference, never a dependency of the
// library), for Geodessa's tests to match on every backend.
//
// Where Geodessa deliberately differs, a case says why, and gives
// Geodessa's documented result instead: for formatting, still
// GeographicLib's, of the longitude reduced first, or with ties rounded
// to even as its C++ does (its JavaScript rounds them up); for parsing,
// an error, or GeographicLib's value of the string as Geodessa reads it.

import { createRequire } from "node:module";
import { writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const require = createRequire(import.meta.url);
const DMS = require("geographiclib-dms");
const VERSION = require("geographiclib-dms/package.json").version;
const CASES = fileURLToPath(new URL("../../src/dms-cases.temper.md", import.meta.url));

// A small deterministic generator (mulberry32), so the cases are the
// same on every run.
function rng(seed) {
  let a = seed >>> 0;
  return () => {
    a = (a + 0x6d2b79f5) >>> 0;
    let t = a;
    t = Math.imul(t ^ (t >>> 15), t | 1);
    t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const random = rng(20261223);
const pick = (list) => list[Math.floor(random() * list.length)];

// ---------------------------------------------------------------------
// Formatting

// Geodessa's styles, by index: GeographicLib's own marks (°, ', "),
// Unicode marks, ASCII marks, and colons. GeographicLib's JavaScript
// writes the first and the last; the other two are the first with its
// marks swapped.
const STYLES = [
  (s) => s,
  (s) => s.replace(/'/g, "′").replace(/"/g, "″"),
  (s) => s.replace(/°/g, "d"),
  null,
];

// toFixed with exact ties rounded to even, as C's printf does, which
// GeographicLib's C++ uses; JavaScript's toFixed rounds them up. A tie
// has an exact decimal expansion of a 5 and then zeros after the last
// kept digit; doubles from 2^-40 up have at most 92 decimals, so
// toFixed(100) shows them exactly.
const toFixed = Number.prototype.toFixed;
function toFixedEven(prec) {
  const x = Number(this);
  const s = toFixed.call(x, prec);
  if (!isFinite(x) || Math.abs(x) < 2 ** -40 || Math.abs(x) >= 1e21) return s;
  const exact = toFixed.call(Math.abs(x), 100);
  const point = exact.indexOf(".");
  const rest = exact.slice(point + 1 + prec);
  if (!/^50*$/.test(rest)) return s;
  const kept = exact.slice(0, point + 1 + prec).replace(/\.$/, "");
  const last = Number(kept[kept.length - 1]);
  if (last % 2 === 1) return s;
  return (x < 0 ? "-" : "") + kept;
}
function encode(angle, trailing, prec, kind, sep, even) {
  if (even) Number.prototype.toFixed = toFixedEven;
  try {
    return DMS.Encode(angle, trailing, prec, kind, sep);
  } finally {
    Number.prototype.toFixed = toFixed;
  }
}

// Longitudes reduced to [-180, 180], with 180 keeping its sign, as
// Geodessa's angNormalize does.
function angNormalize(x) {
  let y = x % 360;
  if (y > 180) y -= 360;
  if (y < -180) y += 360;
  return Math.abs(y) === 180 ? Math.sign(x) * 180 : y;
}

const KIND_NAMES = ["angle", "latitude", "longitude", "azimuth"];

// One case per value, kind, trailing, precision, and style; returns the
// case's Temper text.
function formatCase(value, kind, trailing, prec, style) {
  const sep = STYLES[style] === null ? ":" : undefined;
  const swap = STYLES[style] || ((s) => s);
  const glib = swap(encode(value, trailing, prec, kind, sep, false));
  let expected = glib;
  const reasons = [];
  let v = value;
  if (kind === DMS.LONGITUDE && isFinite(v) && angNormalize(v) !== v) {
    v = angNormalize(v);
    reasons.push("Geodessa reduces longitudes to [-180, 180] first");
  }
  if (kind === DMS.AZIMUTH && Math.abs(v) >= 1e21 && isFinite(v)) {
    v %= 360;
    reasons.push("GeographicLib's JavaScript writes exponents from 1e21, before reducing azimuths; Geodessa reduces them first");
  }
  const even = swap(encode(v, trailing, prec, kind, sep, true));
  if (even !== swap(encode(v, trailing, prec, kind, sep, false))) {
    reasons.push("an exact tie, which GeographicLib's C++ and Geodessa round to even (its JavaScript rounds up)");
  }
  expected = even;
  if (Math.abs(v) >= 1e21 && isFinite(v) && kind !== DMS.AZIMUTH) {
    // GeographicLib's JavaScript switches to exponents here, where
    // toFixed does; every digit instead, of a whole number, so with
    // zero minutes, seconds, and decimals.
    const digits = BigInt(Math.abs(v)).toString();
    expected = swap(DMS.Encode(Math.sign(v), trailing, prec, kind, sep)).replace(/^(-?)0*1/, `$1${digits}`);
    reasons.push("GeographicLib's JavaScript writes exponents from 1e21, where toFixed does; Geodessa writes every digit");
  }
  const reason = expected === glib ? "" : `${reasons.join("; ")}: GeographicLib's JavaScript gives ${glib}`;
  return `new DmsFormatCase(${kind}, ${num(value)}, ${trailing}, ${prec}, ${style}, ${str(expected)}, ${str(reason)})`;
}

function formatCases() {
  const out = [];
  const third = 1 / 3;
  // Hand-picked values: everyday ones, exact ties, carries, the poles and
  // the antimeridian, signed zeros, tiny and large magnitudes, and the
  // special values.
  const special = [
    40.446195, -79.948862, -33.8688, 151.2093, 5.5, -1.5, 0.0, -0.0, 0.125, 0.375, 1.005, 2.5, -2.5,
    third, -2 * third, 89.9999999, 90, -90, 180, -180, 190, -190, -270, 359.9999, 359.99999999, 360,
    -360, 540, -540, 720.5, 10 + 59 / 60 + 59.99996 / 3600, 0.99999999, -0.99999999, 1e-7, -1e-7,
    1e-12, 1e-300, 5e-324, -5e-324, 12345.678, 1e10, 1e15, 2 ** 53, 1e17, 1.2345678901234567e20,
    1e21, -1e22, 1e300, NaN, Infinity, -Infinity,
  ];
  let n = 0;
  for (const value of special) {
    for (let kind = 0; kind < 4; kind++) {
      for (let trailing = 0; trailing < 3; trailing++) {
        // Precisions and styles in turn, each meeting each.
        const prec = [0, 1, 4, 20][n % 4];
        const c = formatCase(value, kind, trailing, prec, Math.floor(n / 4) % 4);
        n += 1;
        if (c) out.push(c);
      }
    }
  }
  // Carries: just under a whole second, minute, or degree at each
  // precision, by a little more and a little less than half a unit in
  // the last place.
  for (let prec = 0; prec <= 6; prec++) {
    const half = 0.5 * 10 ** -prec;
    for (const d of [0, 7, 89, 179]) {
      for (const k of [0.8, 1.2]) {
        out.push(formatCase(d + 59 / 60 + (60 - k * half) / 3600, 0, 2, prec, prec % 4));
        out.push(formatCase(-(d + (60 - k * half) / 60), 1, 1, prec, (prec + 1) % 4));
        out.push(formatCase(d + 1 - k * half, 2, 0, prec, (prec + 2) % 4));
      }
    }
  }
  // Dyadic values, many of them exact ties at some precision, both
  // halves of each tie: the digit before odd and even.
  for (let i = 0; i < 160; i++) {
    const k = 1 + Math.floor(random() * 12);
    const n = Math.floor(random() * 400 * 2 ** k) - 200 * 2 ** k;
    const value = n / 2 ** k;
    out.push(formatCase(value, Math.floor(random() * 4), Math.floor(random() * 3), Math.floor(random() * 9), i % 4));
  }
  // Random values of every kind, trailing component, and precision.
  for (let i = 0; i < 200; i++) {
    const kind = i % 4;
    const range = [400, 90, 540, 720][kind];
    const value = (2 * random() - 1) * range;
    out.push(formatCase(value, Math.floor(random() * 3), Math.floor(random() * 3), Math.floor(random() * 17), (i >> 2) % 4));
  }
  return out.filter((c) => c !== null);
}

// ---------------------------------------------------------------------
// Parsing

// Strings for GeographicLib's Decode. Each is a string, or a string and
// what Geodessa does instead, documented in src/dms.temper.md: `error`
// with the reason, or `as`, a string GeographicLib reads as Geodessa
// reads the first.
const SIGN_AND_HEMISPHERE = "Geodessa refuses a sign and a hemisphere together; GeographicLib multiplies them";
const SUM = "Geodessa has no sums of angles";
const SPACES = "Geodessa ignores spaces around components; GeographicLib refuses them";
const SIXTY = "Geodessa's minutes and seconds must be below 60; GeographicLib takes 60.0 with a fraction";
const NUMBER_WORDS = "Geodessa reads nan, inf, and infinity only, without trailing zeros or MSVC's 1.#INF forms";
const LOOKALIKE = "a character Geodessa doesn't take as a mark, sign, or space";
const PARSE = [
  // GeographicLib's documentation's legal examples.
  "-20.51125", "20d30'40.5\"S", "-20°30'40.5", "-20d30.675",
  ["N-20d30'40.5\"", { error: SIGN_AND_HEMISPHERE }],
  "-20:30:40.5", "4d0'9", "4d9\"", "4d9''", "4:0:9", "004:00:09", "4.0025", "4.0025d", "4d0.15",
  "04:.15", "4:59.99999999999999", ["4:60.0", { error: SIXTY }], "4:59:59.9999999999999",
  ["4:59:60.0", { error: SIXTY }], "5",
  // And its illegal ones.
  "4d5\"4'", "4::5", "4:5:", ":4:5", "4d4.5'4\"", "-N20.5", "1.8e2d", "4:60", "4:59:60",
  // Sums, and exponents, which are sums there.
  "-070:00:45", ["70:01:15W+0:0.5", { error: SUM }], ["70:01:15W-0:0:30W", { error: SUM }],
  ["W70:01:15+0:0:30E", { error: SUM }], "70:01:15W+0:0:15N", "W70:01:15+W0:0:15",
  "7.0E1", ["7.0E+1", { error: SUM }], ["S3-2.5+4.1N", { error: SUM }],
  // Hemispheres, leading and trailing, in either case, and signs.
  "40N", "40n", "N40", "n40", "40S", "S40", "40E", "e40", "40W", "W40", "+40", "-40", "-0", "S0",
  "W0", "+0", "0", "N40S", "N40N", "40NS", ["+40N", { error: SIGN_AND_HEMISPHERE }],
  ["S-40", { error: SIGN_AND_HEMISPHERE }], ["W+40", { error: SIGN_AND_HEMISPHERE }],
  "--5", "+-5", "N", "S", "-", "+", "", " ", ".", "..5", "5..", "1.2.3", "5.", ".5", "0.5", "00.5",
  "05", "079", "0079:00:00",
  // Marks: degrees, minutes, and seconds, in and out of order.
  "40d", "40d30", "40d30'", "40d30'15", "40d30'15\"", "40d30'15.5\"", "30'", "1.5\"", "40d15\"",
  "40'30d", "40\"30'", "40d30d", "40'30'", "40d30'15\"20", "40.5d30'", "40d30.5'15\"", "40d61'",
  "40d59.9'", "40d60'", "40d30'60\"", "40d30'59.99\"", "1d0'36''",
  // Every lookalike GeographicLib takes, and some it doesn't.
  "12°30′45″", "12º30‵45‶", "12⁰30´45˝",
  "12˚30‘45“", "12∘30’45”", "12*30'45\"",
  ["12`30'", { error: LOOKALIKE }], ["12d30‛", { error: LOOKALIKE }],
  ["12d30ʹ", { error: LOOKALIKE }], ["12d30ˊ", { error: LOOKALIKE }],
  ["12d30ˋ", { error: LOOKALIKE }], ["12d30'45‟", { error: LOOKALIKE }],
  ["12d30'45ʺ", { error: LOOKALIKE }], ["12d30′′", { error: LOOKALIKE }],
  "−12.5", "‐12.5", "‑12.5", "–12.5", ["—12.5", { error: LOOKALIKE }],
  ["➖12.5", { error: LOOKALIKE }], ["➕12.5", { error: LOOKALIKE }],
  ["\u206412.5", { error: LOOKALIKE }],
  // Spaces: around the string, and inside.
  "  12.5  ", "\t12.5\n", "\u00a012.5\u00a0", "\u200912.5", "12.5\u202f",
  ["1\u00a02.5", { as: "1:2.5" }], "12d\u200930'",
  ["12d\u200730'", { error: LOOKALIKE }], ["12d\u200a30'", { error: LOOKALIKE }],
  ["12d\u200b30'", { error: LOOKALIKE }], ["12d\u206330'", { error: LOOKALIKE }],
  ["40° 26′ 46″ N", { as: "40°26′46″N" }],
  ["40 26 46", { as: "40:26:46" }], ["N 40", { as: "N40" }], ["40 N", { as: "40N" }],
  ["- 5", { as: "-5" }], ["40 : 30", { as: "40:30" }],
  // Numbers GeographicLib reads specially.
  "nan", "NaN", "-nan", "inf", "-inf", "+Infinity", "INFINITY", "−inf", "nanx", "in", "infinit",
  "infN", "N inf", "inf:0", ["inf0", { error: NUMBER_WORDS }], ["nan00", { error: NUMBER_WORDS }],
  ["1.#INF", { error: NUMBER_WORDS }], ["1.#QNAN", { error: NUMBER_WORDS }],
  // Exponents and other letters.
  "1e5", "1E5", ["1.5e-3", { error: SUM }], "0x10", "12a", "a12", "12N5", "1,5",
  // Large, tiny, and long.
  "12345678901234567890", "0.000000000000000000001", "1:0:0.000000000000000000001",
  "359:59:59.999999999999", "179.99999999999999999", "0." + "0".repeat(40) + "1",
];

// Random strings from formatted angles, which every reader should take.
function randomParses() {
  const out = [];
  const swaps = [
    (s) => s,
    (s) => s.replace(/°/g, "d"),
    (s) => s.replace(/'/g, "′").replace(/"/g, "″"),
    (s) => s.replace(/"/g, "''"),
    (s) => s.toLowerCase(),
    (s) => (/[NSEW]$/.test(s) ? s.slice(-1) + s.slice(0, -1) : s),
  ];
  for (let i = 0; i < 160; i++) {
    const kind = i % 3;
    const value = (2 * random() - 1) * [400, 90, 180][kind];
    const trailing = Math.floor(random() * 3);
    const prec = Math.floor(random() * 10);
    const sep = random() < 0.3 ? ":" : undefined;
    let s = DMS.Encode(value, trailing, prec, kind, sep);
    if (!sep) s = pick(swaps)(s);
    out.push(s);
  }
  return out;
}

function decode(text) {
  try {
    const r = DMS.Decode(text);
    return { ok: true, value: r.val, ind: r.ind };
  } catch (e) {
    return { ok: false };
  }
}

const IND = ["", "lat", "lon"];

function parseCase(entry) {
  const [text, differs] = typeof entry === "string" ? [entry, null] : entry;
  const glib = decode(text);
  let expected = glib;
  let reason = "";
  if (differs && (differs.error || differs.as)) {
    expected = differs.as ? decode(differs.as) : { ok: false };
    reason = (differs.error || SPACES) + ": GeographicLib gives " + describe(glib);
    if (expected.ok === glib.ok && (!glib.ok || Object.is(expected.value, glib.value))) {
      throw new Error(`no difference in ${JSON.stringify(text)}`);
    }
  }
  const value = expected.ok ? expected.value : 0;
  return `new DmsParseCase(${str(text)}, ${expected.ok}, ${num(value)}, ${str(expected.ok ? IND[expected.ind] : "")}, ${str(reason)})`;
}

function describe(r) {
  return r.ok ? `${r.value}${r.ind ? " (" + IND[r.ind] + ")" : ""}` : "an error";
}

// Pairs: GeographicLib's DecodeLatLon takes the two strings apart;
// Geodessa's parseLatLon and parseLonLat, the two joined by `between`.
const PAIRS = [
  ["40d26'46\"N", "79d58'56\"W"], ["79d58'56\"W", "40d26'46\"N"], ["40.446", "-79.982"],
  ["-79.982", "40.446"], ["79.982W", "40.446"], ["40.446", "79.982W"], ["40.446N", "79.982"],
  ["40N", "50S"], ["40E", "50W"], ["91", "0"], ["-90", "0"], ["90", "180"], ["0", "-180"],
  ["N40:26:46", "W79:58:56"], ["S33:52:07.68", "E151:12:33.48"], ["12.5", "-0"], ["-0", "12.5"],
  ["N0", "W0"], ["E0", "S0"], ["90.0000001", "0"], ["nan", "nan"], ["nan", "10"], ["10", "nan"],
  ["inf", "10"], ["-inf", "10"],
];
const LON_RANGE = "Geodessa reduces longitudes to [-180, 180], and refuses them outside [-540, 540), as GeographicLib's C++ DecodeLatLon does";
const LON_PAIRS = [
  ["10", "200"], ["10", "-200"], ["10", "539.5"], ["10", "540"], ["10", "-540"], ["10", "-541"],
  ["10", "inf"], ["10", "-inf"],
];

function decodePair(a, b, lonFirst) {
  try {
    const r = DMS.DecodeLatLon(a, b, lonFirst);
    return { ok: true, lat: r.lat, lon: r.lon };
  } catch (e) {
    return { ok: false };
  }
}

function pairCase(a, b, between, lonFirst) {
  const glib = decodePair(a, b, lonFirst);
  let expected = glib;
  let reason = "";
  // NaN passes, as in GeographicLib's C++.
  if (glib.ok && !Number.isNaN(glib.lon)) {
    const inRange = glib.lon >= -540 && glib.lon < 540;
    if (!inRange || angNormalize(glib.lon) !== glib.lon) {
      expected = inRange ? { ...glib, lon: angNormalize(glib.lon) } : { ok: false };
      reason = `${LON_RANGE}: GeographicLib's JavaScript gives ${glib.lat}, ${glib.lon}`;
    }
  }
  const lat = expected.ok ? expected.lat : 0;
  const lon = expected.ok ? expected.lon : 0;
  return `new DmsPairCase(${str(a + between + b)}, ${lonFirst}, ${expected.ok}, ${num(lat)}, ${num(lon)}, ${str(reason)})`;
}

function pairCases() {
  const out = [];
  for (const [a, b] of PAIRS) {
    for (const lonFirst of [false, true]) {
      out.push(pairCase(a, b, ", ", lonFirst));
      out.push(pairCase(a, b, " ", lonFirst));
    }
  }
  for (const [a, b] of LON_PAIRS) out.push(pairCase(a, b, ", ", false));
  for (let i = 0; i < 40; i++) {
    const lat = (2 * random() - 1) * 90;
    const lon = (2 * random() - 1) * 180;
    const trailing = Math.floor(random() * 3);
    const prec = Math.floor(random() * 8);
    const hemispheres = random() < 0.7;
    const a = DMS.Encode(lat, trailing, prec, hemispheres ? DMS.LATITUDE : DMS.NONE);
    const b = DMS.Encode(lon, trailing, prec, hemispheres ? DMS.LONGITUDE : DMS.NONE);
    const swap = hemispheres && random() < 0.5;
    out.push(pairCase(swap ? b : a, swap ? a : b, random() < 0.5 ? ", " : " ", random() < 0.5));
  }
  return out;
}

// ---------------------------------------------------------------------
// Temper text

// A double as a Temper float literal that reads back exactly.
function num(x) {
  if (Number.isNaN(x)) return "NaN";
  if (x === Infinity) return "Infinity";
  if (x === -Infinity) return "-Infinity";
  if (Object.is(x, -0)) return "-0.0";
  let s = String(x).replace("e+", "e");
  if (!s.includes(".")) s = s.includes("e") ? s.replace("e", ".0e") : s + ".0";
  return s;
}

// A Temper string literal: quotes, backslashes, and `$` escaped, and
// invisible characters (controls, spaces but the plain one, format
// characters) as \u{...}.
function str(s) {
  let out = '"';
  for (const ch of s) {
    const c = ch.codePointAt(0);
    if (ch === '"' || ch === "\\" || ch === "$") out += "\\" + ch;
    else if (c === 32 || /^[\p{L}\p{M}\p{N}\p{P}\p{S}]$/u.test(ch)) out += ch;
    else out += `\\u{${c.toString(16)}}`;
  }
  return out + '"';
}

function main() {
  const lines = [
    "# Coordinate string cases",
    "",
    "Generated by `node scripts/js/dms.mjs` from GeographicLib's DMS, in its",
    `JavaScript package geographiclib-dms ${VERSION} (Charles Karney, MIT; see`,
    "NOTICE); don't edit. Where Geodessa deliberately differs, as",
    "documented in dms.temper.md, a case gives Geodessa's result and says",
    "why, with GeographicLib's.",
    "",
    "A formatted angle: its kind (0 a plain angle, 1 latitude, 2",
    "longitude, 3 azimuth), trailing component, precision, and style (0",
    "GeographicLib's marks, `°`, `'`, and `\"`, 1 Unicode marks, 2 ASCII",
    "marks, 3 colons).",
    "",
    "    class DmsFormatCase(",
    "      public kind: Int,",
    "      public value: Float64,",
    "      public trailing: Int,",
    "      public precision: Int,",
    "      public style: Int,",
    "      public expected: String,",
    "      public difference: String,",
    "    ) {}",
    "",
    "A parsed string: whether it parses, its value, and its hemisphere's",
    "kind (`lat`, `lon`, or empty for none).",
    "",
    "    class DmsParseCase(",
    "      public text: String,",
    "      public ok: Boolean,",
    "      public degrees: Float64,",
    "      public hemisphere: String,",
    "      public difference: String,",
    "    ) {}",
    "",
    "A parsed pair, by `parseLonLat` if `lonFirst`, else `parseLatLon`.",
    "",
    "    class DmsPairCase(",
    "      public text: String,",
    "      public lonFirst: Boolean,",
    "      public ok: Boolean,",
    "      public latitude: Float64,",
    "      public longitude: Float64,",
    "      public difference: String,",
    "    ) {}",
    "",
  ];
  const list = (name, type, items) => {
    lines.push(`    let ${name}: List<${type}> = [`);
    for (const item of items) lines.push(`      ${item},`);
    lines.push("    ];", "");
  };
  list("dmsFormatCases", "DmsFormatCase", formatCases());
  list("dmsParseCases", "DmsParseCase", [...PARSE, ...randomParses()].map(parseCase));
  list("dmsPairCases", "DmsPairCase", pairCases());
  lines.pop();
  writeFileSync(CASES, lines.join("\n") + "\n");
}

main();
