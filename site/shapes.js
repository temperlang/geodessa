// @ts-check
// The simplifying and clipping demo: a shape, drawn flat (longitude
// stretched by the cosine of the middle latitude, so shapes look about
// right), simplified within a tolerance a slider sets, and clipped to a
// box that drags. The measuring is the tour's own (geo.js), so it's what
// `geo --simplify` and `geo --clip` print, drawn.

import { clip, simplify } from "./geo.js";

/** @typedef {Record<string, any>} Geodessa */
/** @typedef {{ south: number, west: number, north: number, east: number }} Box */

/** The slider's tolerance, in meters: quadratic, so the small ones get room. */
export function tolerance(/** @type {number} */ value) {
  return Math.round(((value / 100) ** 2 * 200_000) / 100) * 100;
}

/** @param {number} meters */
function km(meters) {
  return meters < 1000 ? `${meters} m` : `${(meters / 1000).toLocaleString("en", { maximumFractionDigits: 1 })} km`;
}

/**
 * A ring's positions, as drawn, without its closing one.
 *
 * @param {any[]} ring
 */
function open(ring) {
  return ring.slice(0, -1).map((/** @type {any} */ p) => p.point);
}

/**
 * The polygons of a Polygon or MultiPolygon, each a list of rings.
 *
 * @param {Geodessa} g
 * @param {any} shape
 * @returns {any[][][]}
 */
function polygons(g, shape) {
  if (shape instanceof g.MultiPolygon) return [...shape.polygons];
  return shape.rings.length ? [shape.rings] : [];
}

export class Shapes {
  /**
   * @param {Geodessa} g
   * @param {HTMLCanvasElement} canvas
   * @param {HTMLInputElement} slider
   * @param {HTMLOutputElement} value
   * @param {HTMLElement} status
   */
  constructor(g, canvas, slider, value, status) {
    this.g = g;
    this.canvas = canvas;
    this.slider = slider;
    this.value = value;
    this.status = status;
    const context = canvas.getContext("2d");
    if (!context) throw new Error("No 2D canvas");
    this.context = context;
    this.shape = g.parseGeoJson(canvas.dataset.shape ?? "");
    const ring = open(this.shape.rings[0]);
    const lats = ring.map((/** @type {any} */ p) => p.lat);
    const lons = ring.map((/** @type {any} */ p) => p.lon);
    // What's shown: the shape, with a margin.
    const pad = 0.06 * (Math.max(...lons) - Math.min(...lons));
    /** @type {Box} */
    this.view = {
      south: Math.min(...lats) - pad,
      west: Math.min(...lons) - pad,
      north: Math.max(...lats) + pad,
      east: Math.max(...lons) + pad,
    };
    this.stretch = Math.cos((((this.view.south + this.view.north) / 2) * Math.PI) / 180);
    // Across the Gulf of Carpentaria, which splits the part in the box in two.
    /** @type {Box} */
    this.box = { south: -16, west: 133, north: -10, east: 147 };
    /** Simplified shapes, by slider value, as they're asked for. @type {Map<number, any>} */
    this.simplified = new Map();
    /** @type {{ kind: "move" | "corner" | "new", x: number, y: number, box: Box, corner: number } | undefined} */
    this.drag = undefined;
    this.pending = false;
    this.listen();
  }

  /** The colors, read from CSS, so they follow the color scheme. */
  colors() {
    const style = getComputedStyle(this.canvas);
    /** @param {string} name */
    const get = (name) => style.getPropertyValue(name).trim();
    return {
      grid: get("--globe-grid"),
      original: get("--muted"),
      simplified: get("--line-geodesic"),
      clipped: get("--line-rhumb"),
      box: get("--text"),
    };
  }

  /** The canvas's size, in CSS pixels, and the scale from degrees. */
  size() {
    const width = this.canvas.clientWidth;
    const height = this.canvas.clientHeight;
    const v = this.view;
    const scale = Math.min(width / ((v.east - v.west) * this.stretch), height / (v.north - v.south));
    const left = (width - (v.east - v.west) * this.stretch * scale) / 2;
    const top = (height - (v.north - v.south) * scale) / 2;
    return { width, height, scale, left, top };
  }

  /**
   * Where a point is drawn, in CSS pixels.
   *
   * @param {number} lat
   * @param {number} lon
   * @returns {[number, number]}
   */
  xy(lat, lon) {
    const s = this.size();
    return [s.left + (lon - this.view.west) * this.stretch * s.scale, s.top + (this.view.north - lat) * s.scale];
  }

  /**
   * The latitude and longitude at a spot on the canvas, kept in view and
   * rounded to a tenth of a degree.
   *
   * @param {number} x
   * @param {number} y
   */
  at(x, y) {
    const s = this.size();
    const v = this.view;
    const round = (/** @type {number} */ d) => Math.round(d * 10) / 10;
    const lat = Math.max(v.south, Math.min(v.north, v.north - (y - s.top) / s.scale));
    const lon = Math.max(v.west, Math.min(v.east, v.west + (x - s.left) / (this.stretch * s.scale)));
    return { lat: round(lat), lon: round(lon) };
  }

  /** The box's corners, counterclockwise from the south-west one, as drawn. */
  corners() {
    const b = this.box;
    return [this.xy(b.south, b.west), this.xy(b.south, b.east), this.xy(b.north, b.east), this.xy(b.north, b.west)];
  }

  /** Redraws once a frame at most. */
  update() {
    if (this.pending) return;
    this.pending = true;
    requestAnimationFrame(() => {
      this.pending = false;
      this.draw();
    });
  }

  draw() {
    const g = this.g;
    const meters = tolerance(Number(this.slider.value));
    this.value.textContent = km(meters);
    let simple = this.simplified.get(meters);
    if (!simple) {
      simple = simplify(g, this.shape, meters);
      this.simplified.set(meters, simple);
    }
    const b = this.box;
    const clipped = clip(g, simple, new g.LatLon(b.south, b.west), new g.LatLon(b.north, b.east));
    const pieces = polygons(g, clipped);

    const ratio = window.devicePixelRatio || 1;
    const s = this.size();
    if (this.canvas.width !== Math.round(s.width * ratio) || this.canvas.height !== Math.round(s.height * ratio)) {
      this.canvas.width = Math.round(s.width * ratio);
      this.canvas.height = Math.round(s.height * ratio);
    }
    const c = this.context;
    const colors = this.colors();
    c.setTransform(ratio, 0, 0, ratio, 0, 0);
    c.clearRect(0, 0, s.width, s.height);
    c.lineJoin = "round";

    // Every 5 degrees.
    c.strokeStyle = colors.grid;
    c.lineWidth = 1;
    c.beginPath();
    const v = this.view;
    for (let lat = Math.ceil(v.south / 5) * 5; lat <= v.north; lat += 5) {
      c.moveTo(...this.xy(lat, v.west));
      c.lineTo(...this.xy(lat, v.east));
    }
    for (let lon = Math.ceil(v.west / 5) * 5; lon <= v.east; lon += 5) {
      c.moveTo(...this.xy(v.south, lon));
      c.lineTo(...this.xy(v.north, lon));
    }
    c.stroke();

    /** @param {any[]} ring */
    const path = (ring) => {
      for (const [i, p] of open(ring).entries()) {
        const [x, y] = this.xy(p.lat, p.lon);
        if (i === 0) c.moveTo(x, y);
        else c.lineTo(x, y);
      }
      c.closePath();
    };

    // The part in the box, holes and all, under the lines.
    c.beginPath();
    for (const rings of pieces) for (const ring of rings) path(ring);
    c.globalAlpha = 0.3;
    c.fillStyle = colors.clipped;
    c.fill("evenodd");
    c.globalAlpha = 1;
    c.strokeStyle = colors.clipped;
    c.lineWidth = 2.5;
    c.stroke();

    // The shape as given, thin, and simplified, with its positions.
    c.beginPath();
    path(this.shape.rings[0]);
    c.strokeStyle = colors.original;
    c.lineWidth = 1;
    c.globalAlpha = 0.6;
    c.stroke();
    c.globalAlpha = 1;
    c.beginPath();
    path(simple.rings[0]);
    c.strokeStyle = colors.simplified;
    c.lineWidth = 2;
    c.stroke();
    c.fillStyle = colors.simplified;
    for (const p of open(simple.rings[0])) {
      const [x, y] = this.xy(p.lat, p.lon);
      c.fillRect(x - 2, y - 2, 4, 4);
    }

    // The box, with a handle at each corner.
    const corners = this.corners();
    c.strokeStyle = colors.box;
    c.lineWidth = 1.5;
    c.setLineDash([6, 4]);
    c.beginPath();
    corners.forEach(([x, y], i) => (i === 0 ? c.moveTo(x, y) : c.lineTo(x, y)));
    c.closePath();
    c.stroke();
    c.setLineDash([]);
    c.fillStyle = colors.box;
    for (const [x, y] of corners) c.fillRect(x - 4, y - 4, 8, 8);

    const total = this.shape.rings[0].length - 1;
    const kept = simple.rings[0].length - 1;
    const inBox = pieces.reduce((n, rings) => n + rings.reduce((m, ring) => m + ring.length - 1, 0), 0);
    const lat = (/** @type {number} */ x) => g.formatLatitude(x, g.dmsDegrees, 1);
    const lon = (/** @type {number} */ x) => g.formatLongitude(x, g.dmsDegrees, 1);
    const count = pieces.length === 1 ? "1 piece" : `${pieces.length} pieces`;
    this.status.textContent =
      `Simplified within ${km(meters)}: ${kept} of ${total} positions kept. ` +
      `Clipped to ${lat(b.south)} ${lon(b.west)} to ${lat(b.north)} ${lon(b.east)}: ${count}, ${inBox} positions.`;
  }

  /**
   * The spot on the canvas under the pointer.
   *
   * @param {PointerEvent} event
   * @returns {[number, number]}
   */
  spot(event) {
    const rect = this.canvas.getBoundingClientRect();
    return [event.clientX - rect.left, event.clientY - rect.top];
  }

  /**
   * A box with sides in order, at least a tenth of a degree apart, in view.
   *
   * @param {number} south
   * @param {number} west
   * @param {number} north
   * @param {number} east
   */
  setBox(south, west, north, east) {
    const v = this.view;
    const clampLat = (/** @type {number} */ x) => Math.round(Math.max(v.south, Math.min(v.north, x)) * 10) / 10;
    const clampLon = (/** @type {number} */ x) => Math.round(Math.max(v.west, Math.min(v.east, x)) * 10) / 10;
    [south, north] = [Math.min(south, north), Math.max(south, north)].map(clampLat);
    [west, east] = [Math.min(west, east), Math.max(west, east)].map(clampLon);
    if (north - south >= 0.1 && east - west >= 0.1) this.box = { south, west, north, east };
    this.update();
  }

  listen() {
    const canvas = this.canvas;
    this.slider.addEventListener("input", () => this.update());
    canvas.addEventListener("pointerdown", (event) => {
      canvas.setPointerCapture(event.pointerId);
      const [x, y] = this.spot(event);
      const reach = event.pointerType === "mouse" ? 10 : 20;
      const corner = this.corners().findIndex(([cx, cy]) => Math.hypot(cx - x, cy - y) <= reach);
      const [west, north] = this.corners()[3];
      const [east, south] = this.corners()[1];
      const inside = x >= west && x <= east && y >= north && y <= south;
      const kind = corner >= 0 ? "corner" : inside ? "move" : "new";
      this.drag = { kind, x, y, box: { ...this.box }, corner };
    });
    canvas.addEventListener("pointermove", (event) => {
      const [x, y] = this.spot(event);
      const drag = this.drag;
      if (!drag) {
        if (event.pointerType === "mouse") {
          const near = this.corners().some(([cx, cy]) => Math.hypot(cx - x, cy - y) <= 10);
          canvas.style.cursor = near ? "nwse-resize" : "";
        }
        return;
      }
      const now = this.at(x, y);
      const then = this.at(drag.x, drag.y);
      const b = drag.box;
      if (drag.kind === "move") {
        const dlat = now.lat - then.lat;
        const dlon = now.lon - then.lon;
        const v = this.view;
        // Moved as a whole, stopping at the edges of the view.
        const lat = Math.max(v.south - b.south, Math.min(v.north - b.north, dlat));
        const lon = Math.max(v.west - b.west, Math.min(v.east - b.east, dlon));
        this.setBox(b.south + lat, b.west + lon, b.north + lat, b.east + lon);
      } else if (drag.kind === "corner") {
        // The opposite corner stays.
        const south = drag.corner < 2 ? now.lat : b.south;
        const north = drag.corner < 2 ? b.north : now.lat;
        const west = drag.corner === 0 || drag.corner === 3 ? now.lon : b.west;
        const east = drag.corner === 0 || drag.corner === 3 ? b.east : now.lon;
        this.setBox(south, west, north, east);
      } else if (Math.hypot(x - drag.x, y - drag.y) > 4) {
        this.setBox(then.lat, then.lon, now.lat, now.lon);
      }
    });
    const end = () => {
      this.drag = undefined;
    };
    canvas.addEventListener("pointerup", end);
    canvas.addEventListener("pointercancel", end);
    canvas.addEventListener("keydown", (event) => {
      /** @type {Record<string, [number, number]>} */
      const steps = { ArrowLeft: [0, -1], ArrowRight: [0, 1], ArrowUp: [1, 0], ArrowDown: [-1, 0] };
      const step = steps[event.key];
      if (!step) return;
      event.preventDefault();
      const [dlat, dlon] = step;
      const b = this.box;
      if (event.shiftKey) {
        // Shift moves the north-east corner: larger or smaller.
        this.setBox(b.south, b.west, b.north + dlat, b.east + dlon);
      } else {
        const v = this.view;
        const lat = Math.max(v.south - b.south, Math.min(v.north - b.north, dlat));
        const lon = Math.max(v.west - b.west, Math.min(v.east - b.east, dlon));
        this.setBox(b.south + lat, b.west + lon, b.north + lat, b.east + lon);
      }
    });
    new ResizeObserver(() => this.draw()).observe(canvas);
    window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => this.draw());
  }
}
