// @ts-check
// A small globe renderer: an ellipsoid seen from far away (orthographic),
// drawn on a 2D canvas, with a graticule, coastlines when the site has
// them, and lines along the surface. No WebGL and no library: every point
// is placed by the ellipsoid's own geometry, so a flattened body looks
// flattened, at its true scale.
//
// Points are geodetic latitude and longitude in degrees. The renderer
// works in units of the equatorial radius; the caller gives the polar
// radius as a fraction of it.

const RAD = Math.PI / 180;

/** @typedef {{ lat: number, lon: number }} Point */

/**
 * A line to draw along the surface: its points, and how to stroke it.
 *
 * @typedef {{ points: Point[], color: string, width: number, dash: number[], closed?: boolean }} Stroke
 */

/**
 * A marker at a point, with a short label, ringed when selected.
 *
 * @typedef {{ point: Point, label: string, color: string, selected?: boolean }} Marker
 */

/** The colors a globe is painted in, read from CSS. */
export class Palette {
  /** @param {HTMLElement} element */
  constructor(element) {
    const style = getComputedStyle(element);
    /** @param {string} name */
    const get = (name) => style.getPropertyValue(name).trim();
    this.oceanLight = get("--globe-light");
    this.oceanDark = get("--globe-dark");
    this.rim = get("--globe-rim");
    this.grid = get("--globe-grid");
    this.gridStrong = get("--globe-grid-strong");
    this.land = get("--globe-land");
    this.text = get("--globe-text");
    this.halo = get("--globe-halo");
  }
}

export class Globe {
  /**
   * @param {HTMLCanvasElement} canvas
   * @param {Palette} palette
   */
  constructor(canvas, palette) {
    this.canvas = canvas;
    this.palette = palette;
    const context = canvas.getContext("2d");
    if (!context) throw new Error("No 2D canvas");
    this.context = context;
    /** The polar radius over the equatorial one. */
    this.ratio = 1;
    /** Where the viewer is, above this latitude and longitude. */
    this.viewLat = 25;
    this.viewLon = -30;
    this.zoom = 1;
    /** @type {Stroke[]} */
    this.strokes = [];
    /** @type {Marker[]} */
    this.markers = [];
    /** Coastlines, as rings of points, if the site has them. @type {Point[][]} */
    this.coasts = [];
    this.size = { width: 0, height: 0, scale: 1 };
  }

  /** The squared eccentricity of the shape drawn. */
  get e2() {
    return 1 - this.ratio * this.ratio;
  }

  /**
   * A geodetic point's place in space, in equatorial radii.
   *
   * @param {number} lat
   * @param {number} lon
   * @returns {[number, number, number]}
   */
  position(lat, lon) {
    const sinLat = Math.sin(lat * RAD);
    const cosLat = Math.cos(lat * RAD);
    const n = 1 / Math.sqrt(1 - this.e2 * sinLat * sinLat);
    return [n * cosLat * Math.cos(lon * RAD), n * cosLat * Math.sin(lon * RAD), n * (1 - this.e2) * sinLat];
  }

  /** The view's axes: right, up, and toward the viewer. */
  axes() {
    const sinLat = Math.sin(this.viewLat * RAD);
    const cosLat = Math.cos(this.viewLat * RAD);
    const sinLon = Math.sin(this.viewLon * RAD);
    const cosLon = Math.cos(this.viewLon * RAD);
    return {
      right: [-sinLon, cosLon, 0],
      up: [-sinLat * cosLon, -sinLat * sinLon, cosLat],
      toward: [cosLat * cosLon, cosLat * sinLon, sinLat],
    };
  }

  /**
   * Where a geodetic point lands on the canvas, and whether it faces the
   * viewer (its surface normal, the geodetic one, points their way).
   *
   * @param {number} lat
   * @param {number} lon
   * @param {ReturnType<Globe["axes"]>} axes
   */
  project(lat, lon, axes) {
    const [x, y, z] = this.position(lat, lon);
    const { right, up, toward } = axes;
    const normal = [Math.cos(lat * RAD) * Math.cos(lon * RAD), Math.cos(lat * RAD) * Math.sin(lon * RAD), Math.sin(lat * RAD)];
    const facing = normal[0] * toward[0] + normal[1] * toward[1] + normal[2] * toward[2];
    const { width, height, scale } = this.size;
    return {
      x: width / 2 + scale * (x * right[0] + y * right[1] + z * right[2]),
      y: height / 2 - scale * (x * up[0] + y * up[1] + z * up[2]),
      visible: facing >= 0,
    };
  }

  /**
   * The point on the surface under a spot on the canvas, in space (in
   * equatorial radii), or null off the globe.
   *
   * @param {number} px
   * @param {number} py
   * @returns {[number, number, number] | null}
   */
  pick(px, py) {
    const { width, height, scale } = this.size;
    const sx = (px - width / 2) / scale;
    const sy = (height / 2 - py) / scale;
    const { right, up, toward } = this.axes();
    // A point along the line of sight, sx·right + sy·up + t·toward, is on
    // the surface where x² + y² + (z / ratio)² = 1: a quadratic in t.
    const base = [0, 1, 2].map((i) => sx * right[i] + sy * up[i]);
    const k = 1 / (this.ratio * this.ratio);
    const qa = toward[0] ** 2 + toward[1] ** 2 + k * toward[2] ** 2;
    const qb = 2 * (base[0] * toward[0] + base[1] * toward[1] + k * base[2] * toward[2]);
    const qc = base[0] ** 2 + base[1] ** 2 + k * base[2] ** 2 - 1;
    const disc = qb * qb - 4 * qa * qc;
    if (disc < 0) return null;
    const t = (-qb + Math.sqrt(disc)) / (2 * qa);
    return [base[0] + t * toward[0], base[1] + t * toward[1], base[2] + t * toward[2]];
  }

  /**
   * The marker nearest a spot on the canvas, on the side facing the
   * viewer and within `reach` pixels, by its index, or -1.
   *
   * @param {number} px
   * @param {number} py
   * @param {number} reach
   */
  hit(px, py, reach) {
    const axes = this.axes();
    let best = -1;
    let bestDistance = reach;
    for (const [i, marker] of this.markers.entries()) {
      const p = this.project(marker.point.lat, marker.point.lon, axes);
      const distance = Math.hypot(p.x - px, p.y - py);
      if (p.visible && distance <= bestDistance) {
        best = i;
        bestDistance = distance;
      }
    }
    return best;
  }

  /** Fits the canvas to its box, at the screen's pixel density. */
  resize() {
    const box = this.canvas.getBoundingClientRect();
    const density = Math.min(window.devicePixelRatio || 1, 2);
    this.canvas.width = Math.round(box.width * density);
    this.canvas.height = Math.round(box.height * density);
    this.context.setTransform(density, 0, 0, density, 0, 0);
    this.size = { width: box.width, height: box.height, scale: (Math.min(box.width, box.height) / 2) * 0.86 * this.zoom };
  }

  /**
   * Draws a run of points along the surface, its side facing the viewer
   * solid and its far side faint.
   *
   * @param {Point[]} points
   * @param {ReturnType<Globe["axes"]>} axes
   * @param {(front: boolean) => void} stroke strokes the path built so far
   */
  trace(points, axes, stroke) {
    const ctx = this.context;
    for (const front of [false, true]) {
      ctx.beginPath();
      let pen = false;
      for (const point of points) {
        const p = this.project(point.lat, point.lon, axes);
        if (p.visible === front) {
          if (pen) ctx.lineTo(p.x, p.y);
          else ctx.moveTo(p.x, p.y);
          pen = true;
        } else {
          pen = false;
        }
      }
      stroke(front);
    }
  }

  /**
   * Points along a parallel or a meridian, every degree or so.
   *
   * @param {"lat" | "lon"} along
   * @param {number} at
   */
  static gridLine(along, at) {
    /** @type {Point[]} */
    const points = [];
    if (along === "lat") {
      for (let lon = -180; lon <= 180; lon += 2) points.push({ lat: at, lon });
    } else {
      for (let lat = -90; lat <= 90; lat += 1.5) points.push({ lat, lon: at });
    }
    return points;
  }

  draw() {
    const ctx = this.context;
    const { width, height, scale } = this.size;
    const palette = this.palette;
    const axes = this.axes();
    ctx.clearRect(0, 0, width, height);
    const cx = width / 2;
    const cy = height / 2;
    // The outline of an ellipsoid seen from afar is an ellipse: as wide as
    // the equator, and as tall as the view's tilt and the poles make it.
    const s = Math.sin(this.viewLat * RAD);
    const c = Math.cos(this.viewLat * RAD);
    const ry = Math.sqrt(s * s + this.ratio * this.ratio * c * c);

    // A soft halo, then the body, lit from the upper left.
    ctx.save();
    ctx.translate(cx, cy);
    ctx.scale(1, ry);
    const halo = ctx.createRadialGradient(0, 0, scale * 0.95, 0, 0, scale * 1.12);
    halo.addColorStop(0, palette.halo);
    halo.addColorStop(1, "transparent");
    ctx.fillStyle = halo;
    ctx.beginPath();
    ctx.arc(0, 0, scale * 1.12, 0, 2 * Math.PI);
    ctx.fill();
    const light = ctx.createRadialGradient(-0.35 * scale, -0.4 * scale, scale * 0.05, 0, 0, scale);
    light.addColorStop(0, palette.oceanLight);
    light.addColorStop(1, palette.oceanDark);
    ctx.fillStyle = light;
    ctx.beginPath();
    ctx.arc(0, 0, scale, 0, 2 * Math.PI);
    ctx.fill();
    ctx.restore();

    ctx.lineCap = "round";
    ctx.lineJoin = "round";

    // The graticule, every 15°, the equator and prime meridian stronger.
    for (let lat = -75; lat <= 75; lat += 15) {
      this.trace(Globe.gridLine("lat", lat), axes, (front) => {
        if (!front) return;
        ctx.strokeStyle = lat === 0 ? palette.gridStrong : palette.grid;
        ctx.lineWidth = lat === 0 ? 1.2 : 0.8;
        ctx.setLineDash([]);
        ctx.stroke();
      });
    }
    for (let lon = -180; lon < 180; lon += 15) {
      this.trace(Globe.gridLine("lon", lon), axes, (front) => {
        if (!front) return;
        ctx.strokeStyle = lon === 0 ? palette.gridStrong : palette.grid;
        ctx.lineWidth = lon === 0 ? 1.2 : 0.8;
        ctx.setLineDash([]);
        ctx.stroke();
      });
    }

    // Coastlines, when the site has them, on Earth only.
    for (const ring of this.coasts) {
      this.trace(ring, axes, (front) => {
        if (!front) return;
        ctx.strokeStyle = palette.land;
        ctx.lineWidth = 1;
        ctx.setLineDash([]);
        ctx.stroke();
      });
    }

    // The rim, crisp.
    ctx.save();
    ctx.translate(cx, cy);
    ctx.scale(1, ry);
    ctx.beginPath();
    ctx.arc(0, 0, scale, 0, 2 * Math.PI);
    ctx.restore();
    ctx.strokeStyle = palette.rim;
    ctx.lineWidth = 1.5;
    ctx.setLineDash([]);
    ctx.stroke();

    // The lines: faint and thin on the far side, full on the near side.
    for (const stroke of this.strokes) {
      const points = stroke.closed ? [...stroke.points, stroke.points[0]] : stroke.points;
      this.trace(points, axes, (front) => {
        ctx.strokeStyle = stroke.color;
        ctx.globalAlpha = front ? 1 : 0.3;
        ctx.lineWidth = front ? stroke.width : 1;
        ctx.setLineDash(stroke.dash);
        ctx.stroke();
        ctx.globalAlpha = 1;
      });
    }
    ctx.setLineDash([]);

    // Markers, with a ring in the surface's color so they read on any line.
    ctx.font = "600 13px system-ui, sans-serif";
    ctx.textBaseline = "middle";
    for (const marker of this.markers) {
      const p = this.project(marker.point.lat, marker.point.lon, axes);
      ctx.globalAlpha = p.visible ? 1 : 0.35;
      if (marker.selected) {
        ctx.beginPath();
        ctx.arc(p.x, p.y, 11, 0, 2 * Math.PI);
        ctx.lineWidth = 2.5;
        ctx.strokeStyle = palette.text;
        ctx.stroke();
      }
      ctx.beginPath();
      ctx.arc(p.x, p.y, 6, 0, 2 * Math.PI);
      ctx.fillStyle = marker.color;
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = palette.oceanLight;
      ctx.stroke();
      if (marker.label) {
        ctx.lineWidth = 3;
        ctx.strokeStyle = palette.oceanDark;
        ctx.strokeText(marker.label, p.x + 9, p.y - 9);
        ctx.fillStyle = palette.text;
        ctx.fillText(marker.label, p.x + 9, p.y - 9);
      }
      ctx.globalAlpha = 1;
    }
  }
}
