// @ts-check
// Geodessa's site: the language tabs, and the globe. Everything else is
// built into the page by build.py, so it shows before, and without, any
// script.

import { Globe, Palette } from "./globe.js";
import { area, bodies, inverse, parse, parseError, paths } from "./geo.js";

const DEFAULT_LANGUAGE = "py";

// Each row of tabs. Choosing a language in one chooses it in all.
const groups = /** @type {HTMLElement[]} */ ([...document.querySelectorAll('[role="tablist"].tabs')]).map(
  (list) => /** @type {HTMLButtonElement[]} */ ([...list.querySelectorAll('[role="tab"]')]),
);

/**
 * Shows one language's code in every row of tabs.
 *
 * @param {string} lang
 * @param {HTMLButtonElement} [focus] the tab to focus
 */
function choose(lang, focus) {
  for (const tabs of groups) {
    if (!tabs.some((tab) => tab.dataset.lang === lang)) continue;
    for (const tab of tabs) {
      const on = tab.dataset.lang === lang;
      tab.setAttribute("aria-selected", String(on));
      tab.tabIndex = on ? 0 : -1;
      for (const id of (tab.getAttribute("aria-controls") ?? "").split(" ")) {
        const panel = document.getElementById(id);
        if (panel) panel.hidden = !on;
      }
    }
  }
  focus?.focus();
}

for (const tabs of groups) {
  for (const [i, tab] of tabs.entries()) {
    tab.addEventListener("click", () => choose(tab.dataset.lang ?? DEFAULT_LANGUAGE));
    // Arrow keys move along the tabs, and Home and End go to either end, as
    // ARIA's tabs pattern has it.
    tab.addEventListener("keydown", (event) => {
      const last = tabs.length - 1;
      const next = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: last }[event.key];
      if (next === undefined) return;
      event.preventDefault();
      const to = tabs[(next + tabs.length) % tabs.length];
      choose(to.dataset.lang ?? DEFAULT_LANGUAGE, to);
    });
  }
}

// The globe.

/** @param {string} id */
const $ = (id) => /** @type {HTMLElement} */ (document.getElementById(id));

const canvas = /** @type {HTMLCanvasElement} */ ($("globe"));
const fromInput = /** @type {HTMLInputElement} */ ($("from"));
const toInput = /** @type {HTMLInputElement} */ ($("to"));
const fromStatus = $("from-status");
const toStatus = $("to-status");
const vertexInput = /** @type {HTMLTextAreaElement} */ ($("vertices"));
const vertexStatus = $("vertices-status");
const output = $("globe-output");
const legend = $("globe-legend");
const extra = $("globe-extra");
const hint = $("globe-hint");
const pointsPanel = $("mode-points");
const areaPanel = $("mode-area");
const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

// Names the import map resolves, kept in a variable so TypeScript doesn't
// look for them.
const LIBRARY = "geodessa";
/** @type {Record<string, any>} */
const g = await import(LIBRARY);
const BODIES = bodies(g);

let body = BODIES[0];
let mode = "points";
// Which point a click on the globe places next.
let next = "from";

/** The CSS colors of the three lines, by what they are. */
function lineColors() {
  const style = getComputedStyle(canvas);
  /** @param {string} name */
  const get = (name) => style.getPropertyValue(name).trim();
  return { geodesic: get("--line-geodesic"), rhumb: get("--line-rhumb"), sphere: get("--line-sphere") };
}

const globe = new Globe(canvas, new Palette(canvas));
// Dashes tell the lines apart without color too.
const DASH = { geodesic: [], rhumb: [9, 6], sphere: [2, 5] };

/**
 * Says what's wrong with a coordinate string, under its input, as the
 * tour says it, and marks the input invalid.
 *
 * @param {HTMLInputElement | HTMLTextAreaElement} input
 * @param {HTMLElement} status
 * @param {string} message
 */
function invalid(input, status, message) {
  input.setAttribute("aria-invalid", message ? "true" : "false");
  status.textContent = message;
  status.classList.toggle("bad", Boolean(message));
}

/** @param {number} meters */
function km(meters) {
  return meters >= 1e5 ? `${Math.round(meters / 1e3).toLocaleString("en")} km` : `${(meters / 1e3).toFixed(1)} km`;
}

/**
 * A legend row: the line's swatch, drawn as it's drawn, its name, and
 * what it measures.
 *
 * @param {string} color
 * @param {number[]} dash
 * @param {string} name
 * @param {string} value
 */
function legendRow(color, dash, name, value) {
  const row = document.createElement("li");
  const swatch = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  swatch.setAttribute("viewBox", "0 0 36 8");
  swatch.setAttribute("aria-hidden", "true");
  swatch.classList.add("swatch");
  const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
  line.setAttribute("x1", "2");
  line.setAttribute("x2", "34");
  line.setAttribute("y1", "4");
  line.setAttribute("y2", "4");
  line.setAttribute("stroke", color);
  line.setAttribute("stroke-width", "3");
  line.setAttribute("stroke-linecap", "round");
  if (dash.length) line.setAttribute("stroke-dasharray", dash.join(" "));
  swatch.append(line);
  const label = document.createElement("span");
  label.className = "legend-name";
  label.textContent = name;
  const amount = document.createElement("span");
  amount.className = "legend-value";
  amount.textContent = value;
  row.append(swatch, label, amount);
  return row;
}

/** @param {string} text */
function terminal(text, error = false) {
  const pre = document.createElement("pre");
  pre.className = "term";
  pre.tabIndex = 0;
  if (error) {
    const span = document.createElement("span");
    span.className = "stderr";
    span.textContent = text;
    pre.append(span);
  } else {
    pre.textContent = text;
  }
  return pre;
}

/** Measures what the inputs say, and draws it. */
function update() {
  const colors = lineColors();
  globe.ratio = body.ellipsoid.b / body.ellipsoid.a;
  globe.coasts = body.id === "earth" ? coasts : [];
  if (mode === "points") {
    const from = parse(g, fromInput.value);
    const to = parse(g, toInput.value);
    invalid(fromInput, fromStatus, "error" in from ? from.error.message : "");
    invalid(toInput, toStatus, "error" in to ? to.error.message : "");
    if ("error" in from || "error" in to) {
      const [text, error] = "error" in from ? [fromInput.value, from.error] : [toInput.value, /** @type {any} */ (to).error];
      output.replaceChildren(terminal(parseError(text, error), true));
      legend.replaceChildren();
      extra.replaceChildren();
      globe.strokes = [];
      globe.markers = [];
      globe.draw();
      return;
    }
    const start = from.point;
    const end = to.point;
    const result = inverse(g, body.ellipsoid, start, end);
    const drawn = paths(g, body.ellipsoid, start, end, 181);
    globe.strokes = [
      { points: drawn.sphere, color: colors.sphere, width: 2.5, dash: DASH.sphere },
      { points: drawn.rhumb, color: colors.rhumb, width: 2.5, dash: DASH.rhumb },
      { points: drawn.geodesic, color: colors.geodesic, width: 3, dash: DASH.geodesic },
    ];
    globe.markers = [
      { point: start, label: "A", color: colors.geodesic },
      { point: end, label: "B", color: colors.geodesic },
    ];
    output.replaceChildren(terminal(result.lines.join("\n") + "\n"));
    const off = result.sphere - result.line.s12;
    const longer = result.rhumb.s12 - result.line.s12;
    legend.replaceChildren(
      legendRow(colors.geodesic, DASH.geodesic, "Geodesic, the shortest path", km(result.line.s12)),
      legendRow(colors.rhumb, DASH.rhumb, "Rhumb line, one heading", `${km(result.rhumb.s12)}, ${km(longer)} longer`),
      legendRow(
        colors.sphere,
        DASH.sphere,
        "Great circle on a sphere",
        Math.abs(off) < 0.0005 ? `${km(result.sphere)}, the same` : `${km(result.sphere)}, ${off < 0 ? "short" : "over"} by ${km(Math.abs(off))}`,
      ),
    );
    extra.replaceChildren();
    if (body.id === "earth") {
      for (const [name, point] of [["A", start], ["B", end]]) {
        const p = /** @type {{ lat: number, lon: number }} */ (point);
        const item = document.createElement("li");
        const tile = g.latLonToTile(p, 12);
        item.textContent = `${name}: geohash ${g.geohashEncode(p, 9)}, Web Mercator tile 12/${tile.x}/${tile.y}, quadkey ${tile.quadkey()}`;
        extra.append(item);
      }
    }
  } else {
    /** @type {{ lat: number, lon: number }[]} */
    const points = [];
    let problem = "";
    for (const [i, text] of vertexInput.value.split("\n").entries()) {
      if (!text.trim()) continue;
      const parsed = parse(g, text);
      if ("error" in parsed) {
        problem ||= `Line ${i + 1}: ${parsed.error.message}`;
        continue;
      }
      points.push(parsed.point);
    }
    invalid(vertexInput, vertexStatus, problem);
    globe.markers = points.map((point, i) => ({ point, label: String(i + 1), color: colors.geodesic }));
    if (points.length < 3) {
      output.replaceChildren(terminal("Give three points or more, one per line, or click the globe.\n"));
      globe.strokes = [];
      legend.replaceChildren();
      extra.replaceChildren();
      globe.draw();
      return;
    }
    const result = area(g, body.ellipsoid, points);
    /** @type {{ lat: number, lon: number }[]} */
    const edges = [];
    for (const [i, point] of points.entries()) {
      edges.push(...paths(g, body.ellipsoid, point, points[(i + 1) % points.length], 61).geodesic);
    }
    globe.strokes = [{ points: edges, color: colors.geodesic, width: 3, dash: [] }];
    output.replaceChildren(terminal(result.lines.join("\n") + "\n"));
    const a = Math.abs(result.polygon.area) / 1e6;
    legend.replaceChildren(
      legendRow(
        colors.geodesic,
        [],
        "Geodesic edges",
        `${a >= 100 ? Math.round(a).toLocaleString("en") : a.toFixed(1)} km², ${result.polygon.area < 0 ? "clockwise" : "counterclockwise"}`,
      ),
    );
    extra.replaceChildren();
  }
  globe.draw();
}

// Natural Earth's coastlines, packed by scripts/coastlines.py: each line
// longitude and latitude in 1/scale degrees, the first pair as is and
// each next as a difference. Fetched once the globe is drawn, so it never
// holds up the page.
/** @type {{ lat: number, lon: number }[][]} */
let coasts = [];
function loadCoasts() {
  if (!canvas.dataset.coasts) return;
  fetch(canvas.dataset.coasts)
    .then((response) => (response.ok ? response.json() : { scale: 1, lines: [] }))
    .then((/** @type {{ scale: number, lines: number[][] }} */ packed) => {
      coasts = packed.lines.map((line) => {
        const points = [];
        let lon = 0;
        let lat = 0;
        for (let i = 0; i < line.length; i += 2) {
          lon += line[i];
          lat += line[i + 1];
          points.push({ lon: lon / packed.scale, lat: lat / packed.scale });
        }
        return points;
      });
      update();
    })
    .catch(() => {});
}

// Turning the globe: drag, arrow keys, or the buttons. It turns slowly by
// itself until touched, unless motion is reduced.

let spinning = !reduceMotion.matches;
/** @type {number | undefined} */
let flight;

function stopMotion() {
  spinning = false;
  if (flight !== undefined) cancelAnimationFrame(flight);
  flight = undefined;
}

/**
 * Turns the globe to face a point, smoothly unless motion is reduced.
 *
 * @param {number} lat
 * @param {number} lon
 */
function face(lat, lon) {
  stopMotion();
  const target = { lat: Math.max(-70, Math.min(70, lat)), lon };
  if (reduceMotion.matches) {
    globe.viewLat = target.lat;
    globe.viewLon = target.lon;
    globe.draw();
    return;
  }
  const from = { lat: globe.viewLat, lon: globe.viewLon };
  const dlon = ((((target.lon - from.lon) % 360) + 540) % 360) - 180;
  const started = performance.now();
  const step = (/** @type {number} */ now) => {
    const t = Math.min(1, (now - started) / 700);
    const ease = t < 0.5 ? 2 * t * t : 1 - (-2 * t + 2) ** 2 / 2;
    globe.viewLat = from.lat + (target.lat - from.lat) * ease;
    globe.viewLon = from.lon + dlon * ease;
    globe.draw();
    flight = t < 1 ? requestAnimationFrame(step) : undefined;
  };
  flight = requestAnimationFrame(step);
}

/** Turns to the middle of what's drawn. */
function faceDrawing() {
  const path = globe.strokes.at(-1)?.points;
  if (!path?.length) return;
  if (mode === "points") {
    const middle = path[Math.floor(path.length / 2)];
    face(middle.lat, middle.lon);
  } else {
    const first = path[0];
    face(first.lat, first.lon);
  }
}

function spin() {
  if (spinning) {
    globe.viewLon += 0.08;
    globe.draw();
  }
  if (spinning) requestAnimationFrame(spin);
}

/** @type {{ x: number, y: number, lat: number, lon: number, moved: boolean } | undefined} */
let drag;
canvas.addEventListener("pointerdown", (event) => {
  stopMotion();
  canvas.setPointerCapture(event.pointerId);
  drag = { x: event.clientX, y: event.clientY, lat: globe.viewLat, lon: globe.viewLon, moved: false };
});
canvas.addEventListener("pointermove", (event) => {
  if (!drag) return;
  const dx = event.clientX - drag.x;
  const dy = event.clientY - drag.y;
  if (Math.hypot(dx, dy) > 4) drag.moved = true;
  if (!drag.moved) return;
  const perPixel = 90 / globe.size.scale;
  globe.viewLon = drag.lon - dx * perPixel;
  globe.viewLat = Math.max(-89, Math.min(89, drag.lat + dy * perPixel));
  globe.draw();
});
canvas.addEventListener("pointerup", (event) => {
  const was = drag;
  drag = undefined;
  if (!was || was.moved) return;
  const box = canvas.getBoundingClientRect();
  const hit = globe.pick(event.clientX - box.left, event.clientY - box.top);
  if (!hit) return;
  // Back from the drawing's units to meters, and to latitude and
  // longitude by Geodessa's own ECEF conversion.
  const a = body.ellipsoid.a;
  const point = body.ellipsoid.fromEcef(new g.Ecef(hit[0] * a, hit[1] * a, hit[2] * a));
  const text = `${point.lat.toFixed(4)}, ${point.lon.toFixed(4)}`;
  if (mode === "points") {
    const input = next === "from" ? fromInput : toInput;
    input.value = text;
    next = next === "from" ? "to" : "from";
    hint.textContent = `Drag to turn the globe; click to place ${next === "from" ? "A" : "B"}.`;
  } else {
    vertexInput.value = (vertexInput.value.trimEnd() + "\n" + text).trimStart();
  }
  update();
});
canvas.addEventListener("pointercancel", () => {
  drag = undefined;
});
canvas.addEventListener("keydown", (event) => {
  /** @type {Record<string, [number, number]>} */
  const turns = { ArrowLeft: [0, -10], ArrowRight: [0, 10], ArrowUp: [10, 0], ArrowDown: [-10, 0] };
  if (event.key in turns) {
    stopMotion();
    const [dlat, dlon] = turns[event.key];
    globe.viewLat = Math.max(-89, Math.min(89, globe.viewLat + dlat));
    globe.viewLon += dlon;
    globe.draw();
  } else if (event.key === "+" || event.key === "=") {
    zoom(1.25);
  } else if (event.key === "-") {
    zoom(1 / 1.25);
  } else {
    return;
  }
  event.preventDefault();
});

/** @param {number} factor */
function zoom(factor) {
  stopMotion();
  globe.zoom = Math.max(0.6, Math.min(6, globe.zoom * factor));
  globe.resize();
  globe.draw();
}
$("zoom-in").addEventListener("click", () => zoom(1.4));
$("zoom-out").addEventListener("click", () => zoom(1 / 1.4));
$("face").addEventListener("click", () => {
  globe.zoom = 1;
  globe.resize();
  faceDrawing();
});

// Bodies and modes, as radio buttons.

for (const radio of /** @type {HTMLInputElement[]} */ ([...document.querySelectorAll('input[name="body"]')])) {
  radio.addEventListener("change", () => {
    body = BODIES.find((b) => b.id === radio.value) ?? BODIES[0];
    update();
  });
}
for (const radio of /** @type {HTMLInputElement[]} */ ([...document.querySelectorAll('input[name="mode"]')])) {
  radio.addEventListener("change", () => {
    mode = radio.value;
    pointsPanel.hidden = mode !== "points";
    areaPanel.hidden = mode !== "area";
    hint.textContent =
      mode === "points" ? "Drag to turn the globe; click to place A, then B." : "Drag to turn the globe; click to add corners.";
    update();
    faceDrawing();
  });
}

for (const chip of /** @type {HTMLButtonElement[]} */ ([...document.querySelectorAll(".chip[data-from]")])) {
  chip.addEventListener("click", () => {
    fromInput.value = chip.dataset.from ?? "";
    toInput.value = chip.dataset.to ?? "";
    update();
    faceDrawing();
  });
}
for (const chip of /** @type {HTMLButtonElement[]} */ ([...document.querySelectorAll(".chip[data-vertices]")])) {
  chip.addEventListener("click", () => {
    vertexInput.value = (chip.dataset.vertices ?? "").split("|").join("\n");
    update();
    faceDrawing();
  });
}
$("clear").addEventListener("click", () => {
  vertexInput.value = "";
  update();
});

fromInput.addEventListener("input", update);
toInput.addEventListener("input", update);
vertexInput.addEventListener("input", update);
for (const input of [fromInput, toInput]) input.addEventListener("change", faceDrawing);

// Redraws at the new size, and in the new colors when the scheme changes.
new ResizeObserver(() => {
  globe.resize();
  globe.draw();
}).observe(canvas);
window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => {
  globe.palette = new Palette(canvas);
  update();
});

document.body.classList.add("globe-ready");
globe.resize();
update();
const first = globe.strokes.at(-1)?.points;
if (first?.length) {
  const middle = first[Math.floor(first.length / 2)];
  globe.viewLat = Math.max(-60, Math.min(60, middle.lat - 10));
  globe.viewLon = middle.lon - 25;
}
globe.draw();
requestAnimationFrame(spin);
loadCoasts();
