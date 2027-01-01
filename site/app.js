// @ts-check
// Geodessa's site: the language tabs, and the globe. Everything else is
// built into the page by build.py, so it shows before, and without, any
// script.

import { Globe, Palette } from "./globe.js";
import { area, inverse, parse, parseError, paths } from "./geo.js";
import { Shapes } from "./shapes.js";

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
const cornerList = $("corners");
const cornerStatus = $("vertices-status");
const removeButton = /** @type {HTMLButtonElement} */ ($("remove-corner"));
const output = $("globe-output");
const legend = $("globe-legend");
const why = $("globe-why");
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

// The globe shows the Earth. Everything below takes its ellipsoid as
// given, so another body needs only its ellipsoid here (Geodessa has the
// IAU's) and something on its surface worth drawing.
const ellipsoid = g.wgs84;

let mode = "points";
// Which point a click on the globe places next.
let next = "from";
/**
 * The polygon's corners, as typed or placed, in order; blank ones are
 * skipped.
 *
 * @type {string[]}
 */
let corners = (cornerList.dataset.vertices ?? "").split("|").filter(Boolean);
/** The selected corner, by index, or -1. */
let selected = -1;
/** Which corner each of the globe's markers is, in area mode. @type {number[]} */
let markerCorners = [];

const MOVE_POINTS = "Drag to turn the globe, or drag A or B to move it.";
const HINTS = {
  points: `${MOVE_POINTS} Click to place A, then B.`,
  area: "Drag to turn the globe, or drag a corner to move it. Click to add a corner, or click one to select it.",
};

/** The CSS colors of the three lines, by what they are. */
function lineColors() {
  const style = getComputedStyle(canvas);
  /** @param {string} name */
  const get = (name) => style.getPropertyValue(name).trim();
  return { geodesic: get("--line-geodesic"), rhumb: get("--line-rhumb"), sphere: get("--line-sphere") };
}

const globe = new Globe(canvas, new Palette(canvas));
globe.ratio = ellipsoid.b / ellipsoid.a;
// Dashes tell the lines apart without color too.
const DASH = { geodesic: [], rhumb: [9, 6], sphere: [2, 5] };

/**
 * Says what's wrong with a coordinate string, under its input, as the
 * tour says it, and marks the input invalid.
 *
 * @param {HTMLInputElement} input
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

/**
 * How far apart the drawn geodesic and the sphere's great circle get: the
 * largest distance from a point of the geodesic to the great circle's
 * plane, on the sphere of the same mean radius. The plane is through the
 * start and the great circle's middle, which stays well defined for
 * points nearly opposite each other.
 *
 * @param {{ lat: number, lon: number }[]} geodesic
 * @param {{ lat: number, lon: number }[]} sphere
 */
function apart(geodesic, sphere) {
  const unit = (/** @type {{ lat: number, lon: number }} */ p) => {
    const lat = (p.lat * Math.PI) / 180;
    const lon = (p.lon * Math.PI) / 180;
    return [Math.cos(lat) * Math.cos(lon), Math.cos(lat) * Math.sin(lon), Math.sin(lat)];
  };
  const a = unit(sphere[0]);
  const m = unit(sphere[Math.floor(sphere.length / 2)]);
  const n = [a[1] * m[2] - a[2] * m[1], a[2] * m[0] - a[0] * m[2], a[0] * m[1] - a[1] * m[0]];
  const length = Math.hypot(...n);
  if (length < 1e-12) return 0;
  let most = 0;
  for (const point of geodesic) {
    const p = unit(point);
    most = Math.max(most, Math.abs(p[0] * n[0] + p[1] * n[1] + p[2] * n[2]) / length);
  }
  return Math.asin(Math.min(1, most)) * ellipsoid.meanRadius;
}

/**
 * Why the geodesic and the sphere's great circle differ, or don't, in a
 * sentence or two.
 *
 * @param {number} distance the geodesic's length
 * @param {number} gap how far apart the two paths get
 * @param {number} off how far off the sphere's length is
 */
function whyText(distance, gap, off) {
  if (distance < 1) return "";
  if (gap >= 50e3) {
    return (
      `Why the paths part: A and B are nearly opposite each other, so paths in many directions are almost equally short, ` +
      `and the Earth's flattening, slight as it is, moves the shortest one up to ${km(gap)} from the sphere's great circle.`
    );
  }
  return (
    `Here the geodesic and the sphere's great circle stay within ${gap < 1e3 ? `${Math.round(gap)} m` : km(gap)} of each other, too close to tell apart on the globe: ` +
    `the sphere errs in the length, by ${km(Math.abs(off))}, more than in the path. ` +
    `They part for points nearly opposite each other, such as Wellington and Salamanca.`
  );
}

/** @param {number} i */
function cornerInput(i) {
  return /** @type {HTMLInputElement | null} */ (document.getElementById(`corner-${i}`));
}

/**
 * Lists the corners, each in a text field with a button to remove it.
 *
 * @param {number} [focus] the corner whose field to focus
 */
function renderCorners(focus = -1) {
  cornerList.replaceChildren(
    ...corners.map((text, i) => {
      const row = document.createElement("li");
      row.className = "coord-row";
      const label = document.createElement("label");
      label.htmlFor = `corner-${i}`;
      label.textContent = String(i + 1);
      const input = document.createElement("input");
      input.id = `corner-${i}`;
      input.type = "text";
      input.value = text;
      input.spellcheck = false;
      input.autocomplete = "off";
      input.setAttribute("autocapitalize", "off");
      input.setAttribute("aria-describedby", "vertices-status");
      input.addEventListener("input", () => {
        corners[i] = input.value;
        update();
      });
      input.addEventListener("focus", () => select(i));
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "remove";
      remove.textContent = "×";
      remove.setAttribute("aria-label", `Remove corner ${i + 1}`);
      remove.addEventListener("click", () => removeCorner(i, true));
      row.append(label, input, remove);
      return row;
    }),
  );
  if (focus >= 0) cornerInput(focus)?.focus();
}

/**
 * Selects a corner, or none, and says what can be done with it.
 *
 * @param {number} i
 */
function select(i) {
  selected = i;
  hint.textContent =
    i >= 0 ? `Corner ${i + 1} selected: drag it to move it, or remove it with “Remove corner ${i + 1}” or the Delete key.` : HINTS.area;
  update();
}

/**
 * Removes a corner, and keeps the keyboard's place in the list.
 *
 * @param {number} i
 * @param {boolean} [fromList] whether a button in the list did it
 */
function removeCorner(i, fromList = false) {
  if (i < 0 || i >= corners.length) return;
  corners.splice(i, 1);
  selected = -1;
  renderCorners();
  hint.textContent = `Removed corner ${i + 1}.`;
  if (fromList) {
    const buttons = /** @type {HTMLButtonElement[]} */ ([...cornerList.querySelectorAll("button.remove")]);
    (buttons[Math.min(i, buttons.length - 1)] ?? $("add-corner")).focus();
  }
  update();
}

/** Measures what the inputs say, and draws it. */
function update() {
  const colors = lineColors();
  globe.coasts = coasts;
  why.textContent = "";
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
    const result = inverse(g, ellipsoid, start, end);
    const drawn = paths(g, ellipsoid, start, end, 181);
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
    why.textContent = whyText(result.line.s12, apart(drawn.geodesic, drawn.sphere), off);
    extra.replaceChildren();
    for (const [name, point] of [["A", start], ["B", end]]) {
      const p = /** @type {{ lat: number, lon: number }} */ (point);
      const item = document.createElement("li");
      const tile = g.latLonToTile(p, 12);
      item.textContent = `${name}: MGRS ${g.toMgrs(p, 5)}, geohash ${g.geohashEncode(p, 9)}, Web Mercator tile 12/${tile.x}/${tile.y}, quadkey ${tile.quadkey()}`;
      extra.append(item);
    }
  } else {
    /** @type {{ lat: number, lon: number }[]} */
    const points = [];
    markerCorners = [];
    let problem = "";
    for (const [i, text] of corners.entries()) {
      const parsed = text.trim() ? parse(g, text) : undefined;
      const message = parsed && "error" in parsed ? parsed.error.message : "";
      cornerInput(i)?.setAttribute("aria-invalid", message ? "true" : "false");
      if (message) problem ||= `Corner ${i + 1}: ${message}`;
      if (parsed && "point" in parsed) {
        points.push(parsed.point);
        markerCorners.push(i);
      }
    }
    cornerStatus.textContent = problem;
    cornerStatus.classList.toggle("bad", Boolean(problem));
    const last = selected >= 0 ? selected : corners.length - 1;
    removeButton.textContent = selected >= 0 ? `Remove corner ${selected + 1}` : "Remove the last corner";
    removeButton.disabled = last < 0;
    globe.markers = points.map((point, k) => ({
      point,
      label: String(markerCorners[k] + 1),
      color: colors.geodesic,
      selected: markerCorners[k] === selected,
    }));
    if (points.length < 3) {
      output.replaceChildren(terminal("Give three corners or more: click the globe, or add them here.\n"));
      globe.strokes = [];
      legend.replaceChildren();
      extra.replaceChildren();
      globe.draw();
      return;
    }
    const result = area(g, ellipsoid, points);
    /** @type {{ lat: number, lon: number }[]} */
    const edges = [];
    for (const [i, point] of points.entries()) {
      edges.push(...paths(g, ellipsoid, point, points[(i + 1) % points.length], 61).geodesic);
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

// Redraws once a frame at most, while a point is dragged.
let pending = false;
function updateSoon() {
  if (pending) return;
  pending = true;
  requestAnimationFrame(() => {
    pending = false;
    update();
  });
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

// Pressing on the globe turns it, unless the press is on a point (A, B,
// or a corner), which it then moves. Fingers get a wider reach than a
// mouse.

/**
 * The spot on the canvas under the pointer.
 *
 * @param {PointerEvent} event
 * @returns {[number, number]}
 */
function spot(event) {
  const box = canvas.getBoundingClientRect();
  return [event.clientX - box.left, event.clientY - box.top];
}

/** @param {PointerEvent} event */
function pointAt(event) {
  return globe.hit(...spot(event), event.pointerType === "mouse" ? 14 : 24);
}

/**
 * The latitude and longitude under the pointer, as text the inputs take,
 * or "" off the globe. Back from the drawing's units to meters, and to
 * latitude and longitude by Geodessa's own ECEF conversion.
 *
 * @param {PointerEvent} event
 */
function surfaceAt(event) {
  const hit = globe.pick(...spot(event));
  if (!hit) return "";
  const a = ellipsoid.a;
  const point = ellipsoid.fromEcef(new g.Ecef(hit[0] * a, hit[1] * a, hit[2] * a));
  return `${point.lat.toFixed(4)}, ${point.lon.toFixed(4)}`;
}

/**
 * Moves a marker's point, A, B, or a corner, to where a coordinate string
 * says.
 *
 * @param {number} marker
 * @param {string} text
 */
function movePoint(marker, text) {
  if (mode === "points") {
    (marker === 0 ? fromInput : toInput).value = text;
  } else {
    const i = markerCorners[marker];
    corners[i] = text;
    const input = cornerInput(i);
    if (input) input.value = text;
  }
  updateSoon();
}

/** @type {{ x: number, y: number, lat: number, lon: number, moved: boolean, point: number } | undefined} */
let drag;
canvas.addEventListener("pointerdown", (event) => {
  stopMotion();
  canvas.setPointerCapture(event.pointerId);
  const point = pointAt(event);
  drag = { x: event.clientX, y: event.clientY, lat: globe.viewLat, lon: globe.viewLon, moved: false, point };
  canvas.style.cursor = point >= 0 ? "grabbing" : "";
});
canvas.addEventListener("pointermove", (event) => {
  if (!drag) {
    // Hovering: a hand over the points, to say they move.
    if (event.pointerType === "mouse") canvas.style.cursor = pointAt(event) >= 0 ? "grab" : "";
    return;
  }
  const dx = event.clientX - drag.x;
  const dy = event.clientY - drag.y;
  if (Math.hypot(dx, dy) > 4) drag.moved = true;
  if (!drag.moved) return;
  if (drag.point >= 0) {
    const text = surfaceAt(event);
    if (text) movePoint(drag.point, text);
    return;
  }
  const perPixel = 90 / globe.size.scale;
  globe.viewLon = drag.lon - dx * perPixel;
  globe.viewLat = Math.max(-89, Math.min(89, drag.lat + dy * perPixel));
  globe.draw();
});
canvas.addEventListener("pointerup", (event) => {
  const was = drag;
  drag = undefined;
  canvas.style.cursor = was && was.point >= 0 && event.pointerType === "mouse" ? "grab" : "";
  if (!was) return;
  if (was.point >= 0) {
    // A corner pressed, moved or not, is the selected one.
    if (mode === "area") select(markerCorners[was.point]);
    return;
  }
  if (was.moved) return;
  const text = surfaceAt(event);
  if (!text) return;
  if (mode === "points") {
    const input = next === "from" ? fromInput : toInput;
    input.value = text;
    next = next === "from" ? "to" : "from";
    hint.textContent = `${MOVE_POINTS} Click to place ${next === "from" ? "A" : "B"}.`;
  } else {
    corners.push(text);
    selected = -1;
    renderCorners();
    hint.textContent = HINTS.area;
  }
  update();
});
canvas.addEventListener("pointercancel", () => {
  drag = undefined;
  canvas.style.cursor = "";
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
  } else if ((event.key === "Delete" || event.key === "Backspace") && mode === "area" && selected >= 0) {
    removeCorner(selected);
  } else if (event.key === "Escape" && mode === "area" && selected >= 0) {
    select(-1);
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

// Modes, as radio buttons, and the examples.

for (const radio of /** @type {HTMLInputElement[]} */ ([...document.querySelectorAll('input[name="mode"]')])) {
  radio.addEventListener("change", () => {
    mode = radio.value;
    selected = -1;
    pointsPanel.hidden = mode !== "points";
    areaPanel.hidden = mode !== "area";
    hint.textContent = mode === "points" ? HINTS.points : HINTS.area;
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
    corners = (chip.dataset.vertices ?? "").split("|");
    selected = -1;
    renderCorners();
    hint.textContent = HINTS.area;
    update();
    faceDrawing();
  });
}
$("add-corner").addEventListener("click", () => {
  corners.push("");
  renderCorners(corners.length - 1);
  update();
});
removeButton.addEventListener("click", () => {
  removeCorner(selected >= 0 ? selected : corners.length - 1);
  if (removeButton.disabled) $("add-corner").focus();
});
$("clear").addEventListener("click", () => {
  corners = [];
  selected = -1;
  renderCorners();
  hint.textContent = HINTS.area;
  update();
});

fromInput.addEventListener("input", update);
toInput.addEventListener("input", update);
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
renderCorners();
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

// The simplifying and clipping demo, when the build gave it a shape.
const shapes = /** @type {HTMLCanvasElement} */ ($("shapes"));
if (shapes.dataset.shape) {
  new Shapes(
    g,
    shapes,
    /** @type {HTMLInputElement} */ ($("tolerance")),
    /** @type {HTMLOutputElement} */ ($("tolerance-value")),
    $("shapes-status"),
  ).draw();
} else {
  $("shapes-demo").hidden = true;
}
