/* SPDX-FileCopyrightText: 2026 Mohamed Abdelrahman Ebrahim
   SPDX-License-Identifier: MIT */

/* Baked basemap for the "simulation" view (the realistic city twin) — an albedo texture of the
   land around (and under) the city, draped on the twin's ground plane so the detailed city does
   not sit on an empty plain.

   Renders OpenFreeMap vector tiles (OpenMapTiles schema, © OpenStreetMap contributors; free, no
   key — same source as ui/observatory/js/ui/basemap.js) with the vendored MapLibre GL JS in
   headless Chrome, driven over the DevTools protocol. The style is purpose-made: an ALBEDO the
   3D scene lights itself (golden hour / day / night), so no labels, buildings, hillshade, shadows,
   icons or outlines — soft, slightly desaturated land cover in the twin's own polder palette,
   slate water, towns as muted warm grey, only the main roads as faint light lines.

   Writes (default: Amsterdam):
     city_workspaces/<city>/spatial/layers/twin/basemap.jpg
     city_workspaces/<city>/spatial/layers/twin/basemap.json
     (the source folder: tools/build_app_catalog.py copies spatial/layers into
     ui/observatory/data/cities/<city>/layers on every build, replacing what was there)
       {"bounds":[west,south,east,north], "projection":"mercator", "width":W, "height":H,
        "attribution":"© OpenStreetMap contributors · OpenFreeMap / OpenMapTiles"}
     bounds are the exact geographic edges of the image, read back from map.getBounds();
     Web Mercator image: x is linear in lon, y is linear in mercator-y (NOT in lat).

   The map size is computed from the bounds (long side = --size px) so the canvas covers the
   requested box exactly; the requested south/north (or west/east on the short side) can move by
   < 1 px through rounding — the JSON always carries the read-back values.

   Needs: node >= 22 (global fetch/WebSocket), Chrome / Chrome for Testing (GPU headless), network
   access to tiles.openfreemap.org. Uses (or starts and later stops) Chrome on --port; it serves
   the project root on a throw-away local port so the page can import ui/observatory/vendor/.
   Takes ~10 s once Chrome is up (≈225 z12 tiles + 225 over-zoomed z10 tiles, a few MB of network).

   Usage:
     node tools/bake_twin_basemap.mjs
     node tools/bake_twin_basemap.mjs --center 4.93127,52.35433 --span 0.62,0.37 \
         --size 4096 --quality 0.8 --out city_workspaces/amsterdam/spatial/layers/twin
     node tools/bake_twin_basemap.mjs --bounds 4.31,51.98,5.55,52.72 --preview preview.jpg
   Options:
     --center lon,lat --span dlon,dlat   half-extent box around a centre (default: Amsterdam twin origin)
     --bounds w,s,e,n                     explicit box (overrides --center/--span)
     --size N        long side in px (default 4096; max 8192)
     --quality Q     JPEG quality 0..1 (default 0.8 → ≈3 MB for Amsterdam at --detail 1)
     --detail D      draw the map D zoom levels finer than the image scale (default 1: z12 tiles for
                     a 4096 px Amsterdam box — sharper fields and canals; 0 = z11, coarser, faster)
     --out DIR       output directory (default city_workspaces/amsterdam/spatial/layers/twin)
     --name NAME     file stem (default basemap → basemap.jpg / basemap.json)
     --preview PATH  also write a 1200 px preview JPEG (via macOS `sips`)
     --port P        Chrome remote-debugging port (default 9334)
     --chrome PATH   Chrome binary (default: Playwright's Chrome for Testing; env CHROME also works)
     --keep-chrome   do not stop a Chrome this script started
*/

import fs from "node:fs";
import http from "node:http";
import os from "node:os";
import path from "node:path";
import { spawn, execFileSync } from "node:child_process";
import { fileURLToPath } from "node:url";

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const OFM = "https://tiles.openfreemap.org/planet";
const ATTRIBUTION = "© OpenStreetMap contributors · OpenFreeMap / OpenMapTiles";
const DEFAULT_CHROME = path.join(os.homedir(),
  "Library/Caches/ms-playwright/chromium-1243/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing");

/* ---------- options ---------- */
function parseArgs(argv) {
  const o = {
    center: [4.93127, 52.35433], span: [0.62, 0.37], bounds: null,
    size: 4096, quality: 0.8, name: "basemap",
    out: "city_workspaces/amsterdam/spatial/layers/twin",
    detail: 1, preview: null, port: 9334, chrome: process.env.CHROME || DEFAULT_CHROME, keepChrome: false,
  };
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i], v = () => argv[++i];
    const nums = () => v().split(",").map(Number);
    if (k === "--center") o.center = nums();
    else if (k === "--span") o.span = nums();
    else if (k === "--bounds") o.bounds = nums();
    else if (k === "--size") o.size = Math.min(8192, +v());
    else if (k === "--detail") o.detail = +v();
    else if (k === "--quality") o.quality = +v();
    else if (k === "--out") o.out = v();
    else if (k === "--name") o.name = v();
    else if (k === "--preview") o.preview = v();
    else if (k === "--port") o.port = +v();
    else if (k === "--chrome") o.chrome = v();
    else if (k === "--keep-chrome") o.keepChrome = true;
    else throw new Error(`unknown option ${k}`);
  }
  if (!o.bounds) o.bounds = [o.center[0] - o.span[0], o.center[1] - o.span[1], o.center[0] + o.span[0], o.center[1] + o.span[1]];
  return o;
}

/* ---------- Web Mercator geometry: canvas size + centre/zoom that cover the box ---------- */
const mercY = (lat) => (1 - Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360)) / Math.PI) / 2;
const latFromMercY = (y) => (360 / Math.PI) * Math.atan(Math.exp(Math.PI * (1 - 2 * y))) - 90;

function frame([w, s, e, n], size) {
  const wx = (e - w) / 360, wy = mercY(s) - mercY(n);
  const world = size / Math.max(wx, wy);          // world size in px
  return {
    width: Math.round(wx * world), height: Math.round(wy * world),
    zoom: Math.log2(world / 512),                  // MapLibre: world = 512 · 2^zoom
    center: [(w + e) / 2, latFromMercY((mercY(s) + mercY(n)) / 2)],
  };
}

/* ---------- the albedo style ---------- */
/* px: CSS px per output pixel (2^detail); tiles: the OpenFreeMap tile URL template (from its TileJSON) */
export function albedoStyle({ px = 1, tiles } = {}) {
  const C = {
    base: "#b4c196",
    fields: ["#a9bb88", "#bcc79a", "#c6c8a0", "#a2b585", "#b7c08f", "#c2c39a"],
    wood: "#7fa36a", park: "#a9c48c", wet: "#9fb388", heath: "#aab18c", sand: "#d3cdb4",
    water: "#2e4a55",
    town: "#c4bfb0", industry: "#bdb9ad", commerce: "#c2bdaf", rail: "#c0bcb0",
    aerodrome: "#bec4a4", runway: "#cfcdc6", road: "#d9d6cc",
  };
  const cls = ["get", "class"], sub = ["get", "subclass"];
  const notTunnel = ["!=", ["get", "brunnel"], "tunnel"];
  /* polder patchwork: OpenMapTiles has no stable per-field id, so vary the tone by subclass and,
     within a subclass, by a cheap hash of the feature's id when the tiles carry one */
  const pick = (offset) => ["match", ["%", ["+", offset, ["%", ["to-number", ["id"], 0], 6]], 6],
    0, C.fields[0], 1, C.fields[1], 2, C.fields[2], 3, C.fields[3], 4, C.fields[4], C.fields[5]];
  /* a bake renders ONE zoom, so line widths are plain output-pixel widths: {class: px, "*": default} */
  const widths = (t) => ["match", cls, ...Object.entries(t).filter(([c]) => c !== "*").flatMap(([c, w]) => [c, w * px]), t["*"] * px];

  return {
    version: 8,
    sources: {
      ofm: { type: "vector", tiles: [tiles], minzoom: 0, maxzoom: 14, attribution: ATTRIBUTION },
      /* the same tiles capped at z10 (over-zoomed): OpenMapTiles drops small water areas there, so this
         carries only the real lakes, rivers and sea — see the two water layers below */
      ofm_lo: { type: "vector", tiles: [tiles], minzoom: 0, maxzoom: 10 },
    },
    layers: [
      { id: "bg", type: "background", paint: { "background-color": C.base } },

      /* farmland / meadow quilt */
      {
        id: "fields", type: "fill", source: "ofm", "source-layer": "landcover",
        filter: ["any", ["==", cls, "farmland"], ["match", sub, ["meadow", "grassland", "grass", "village_green", "farmyard"], true, false]],
        paint: {
          "fill-antialias": false,
          "fill-color": ["match", sub,
            "farmland", pick(0), "meadow", pick(1), "grassland", pick(2),
            "orchard", "#a7b987", "plant_nursery", "#b2bd8e", "vineyard", "#b2bd8e",
            "farmyard", "#c0c0a0", pick(3)],
        },
      },
      { id: "wetland", type: "fill", source: "ofm", "source-layer": "landcover", filter: ["==", cls, "wetland"], paint: { "fill-antialias": false, "fill-color": C.wet } },
      { id: "sand", type: "fill", source: "ofm", "source-layer": "landcover", filter: ["==", cls, "sand"], paint: { "fill-antialias": false, "fill-color": C.sand } },
      { id: "heath", type: "fill", source: "ofm", "source-layer": "landcover", filter: ["match", sub, ["heath", "scrub", "fell"], true, false], paint: { "fill-antialias": false, "fill-color": C.heath } },

      /* towns: built-up land use as muted warm grey-beige */
      {
        id: "town", type: "fill", source: "ofm", "source-layer": "landuse",
        filter: ["match", cls, ["residential", "suburb", "quarter", "neighbourhood", "commercial", "retail", "industrial", "garages", "railway", "hospital", "school", "university", "college", "military", "bus_station", "dam"], true, false],
        paint: {
          "fill-antialias": false,
          "fill-color": ["match", cls, "industrial", C.industry, "garages", C.industry, "railway", C.rail, "commercial", C.commerce, "retail", C.commerce, C.town],
        },
      },
      { id: "quarry", type: "fill", source: "ofm", "source-layer": "landuse", filter: ["match", cls, ["quarry", "landfill"], true, false], paint: { "fill-antialias": false, "fill-color": "#c9c3ae" } },

      /* greens on top of the town: woods, parks, sports grounds, cemeteries */
      { id: "wood", type: "fill", source: "ofm", "source-layer": "landcover", filter: ["==", cls, "wood"], paint: { "fill-antialias": false, "fill-color": C.wood } },
      {
        id: "town-green", type: "fill", source: "ofm", "source-layer": "landcover",
        filter: ["all", ["==", cls, "grass"], ["match", sub, ["park", "garden", "recreation_ground", "golf_course", "allotments", "cemetery", "pitch", "playground"], true, false]],
        paint: { "fill-antialias": false, "fill-color": ["match", sub, "allotments", "#a3bb86", "golf_course", "#a6c489", C.park] },
      },
      { id: "town-green-lu", type: "fill", source: "ofm", "source-layer": "landuse", filter: ["match", cls, ["cemetery", "pitch", "stadium", "playground", "zoo", "theme_park"], true, false], paint: { "fill-antialias": false, "fill-color": ["match", cls, "cemetery", "#9fba84", C.park] } },
      { id: "park", type: "fill", source: "ofm", "source-layer": "park", filter: ["==", cls, "park"], paint: { "fill-antialias": false, "fill-color": C.park, "fill-opacity": 0.8 } },

      /* airports */
      { id: "aerodrome", type: "fill", source: "ofm", "source-layer": "aeroway", filter: ["all", ["==", ["geometry-type"], "Polygon"], ["==", cls, "aerodrome"]], paint: { "fill-antialias": false, "fill-color": C.aerodrome } },
      { id: "apron", type: "fill", source: "ofm", "source-layer": "aeroway", filter: ["all", ["==", ["geometry-type"], "Polygon"], ["match", cls, ["apron"], true, false]], paint: { "fill-antialias": false, "fill-color": "#c8c5bb" } },

      /* water */
      /* water in two passes: big water solid (z10 geometry), then the full-detail water at half
         strength — the polder ditches are mapped as thousands of thin water polygons (class lake) and
         at full strength they hatch the fields dark; at ~0.4 they read as the soft ditch texture they
         are from the air, while open water (drawn twice) stays solid */
      { id: "water-big", type: "fill", source: "ofm_lo", "source-layer": "water", filter: notTunnel, paint: { "fill-antialias": true, "fill-color": C.water } },
      { id: "water", type: "fill", source: "ofm", "source-layer": "water", filter: notTunnel, paint: { "fill-antialias": true, "fill-color": C.water, "fill-opacity": 0.42 } },
      {
        id: "waterway", type: "line", source: "ofm", "source-layer": "waterway",
        filter: ["all", notTunnel, ["match", cls, ["river", "canal", "stream", "drain", "ditch"], true, false]],
        layout: { "line-cap": "round", "line-join": "round" },
        paint: {
          "line-color": C.water,
          "line-width": widths({ river: 1.1, canal: 0.9, "*": 0.5 }),
          /* the polder ditch grid is real and reads from the air, but only as a soft texture */
          "line-opacity": ["match", cls, "river", 1, "canal", 0.9, "stream", 0.45, 0.28],
        },
      },

      /* runways + taxiways (lines and polygons) */
      { id: "runway-poly", type: "fill", source: "ofm", "source-layer": "aeroway", filter: ["all", ["==", ["geometry-type"], "Polygon"], ["match", cls, ["runway", "taxiway"], true, false]], paint: { "fill-color": C.runway } },
      {
        id: "runway", type: "line", source: "ofm", "source-layer": "aeroway",
        filter: ["all", ["==", ["geometry-type"], "LineString"], ["match", cls, ["runway", "taxiway"], true, false]],
        layout: { "line-cap": "butt" },
        paint: { "line-color": C.runway, "line-width": widths({ runway: 2.2, "*": 0.8 }), "line-opacity": ["match", cls, "runway", 1, 0.7] },
      },

      /* rail: very faint */
      {
        id: "rail", type: "line", source: "ofm", "source-layer": "transportation",
        filter: ["all", notTunnel, ["==", cls, "rail"], ["!", ["has", "service"]]],
        paint: { "line-color": "#b8b3a6", "line-width": 0.7 * px, "line-opacity": 0.45 },
      },
      /* roads: main network only, thin light lines (~1–2 px at z11) */
      {
        id: "roads", type: "line", source: "ofm", "source-layer": "transportation",
        filter: ["all", notTunnel, ["match", cls, ["motorway", "trunk", "primary", "secondary"], true, false]],
        layout: { "line-cap": "round", "line-join": "round", "line-sort-key": ["match", cls, "motorway", 4, "trunk", 3, "primary", 2, 1] },
        paint: {
          "line-color": C.road,
          "line-width": widths({ motorway: 1.8, trunk: 1.6, primary: 1.2, "*": 0.9 }),
          "line-opacity": ["match", cls, "secondary", 0.45, "primary", 0.75, 0.9],
        },
      },
    ],
  };
}

/* ---------- the bake page (served from memory) ---------- */
const PAGE = `<!doctype html><meta charset="utf-8"><title>bake</title>
<link rel="stylesheet" href="/ui/observatory/vendor/maplibre-gl/maplibre-gl.css">
<style>html,body{margin:0;background:#000} #map{position:absolute;left:0;top:0}</style>
<div id="map"></div>
<script type="module">
import { Map as MapLibre } from "/ui/observatory/vendor/maplibre-gl/maplibre-gl.mjs";
window.bake = async ({ style, width, height, pixelRatio, center, zoom, quality }) => {
  const el = document.getElementById("map");
  el.style.width = width + "px"; el.style.height = height + "px";
  const map = new MapLibre({
    container: el, style, center, zoom, bearing: 0, pitch: 0,
    pixelRatio, maxCanvasSize: [8192, 8192], interactive: false, attributionControl: false,
    fadeDuration: 0, renderWorldCopies: false, maxZoom: 22,
    canvasContextAttributes: { preserveDrawingBuffer: true, antialias: true },
  });
  window.__map = map;
  const errors = [];
  map.on("error", (e) => errors.push(String(e.error?.message || e.error || e)));
  await new Promise((r, j) => {
    map.once("load", r);
    setTimeout(() => j(new Error("style did not load: " + (errors.join(" | ") || "timeout"))), 60000);
    map.on("error", () => { if (!map.isStyleLoaded() && !map.style?._loaded) j(new Error("style error: " + errors.join(" | "))); });
  });
  /* poll (events can fire before we listen): style + every tile loaded and stable for 1 s */
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const t0 = performance.now();
  for (let stable = 0; stable < 4 && performance.now() - t0 < 240000; ) {
    await sleep(250);
    stable = map.loaded() && map.areTilesLoaded() && !map.isMoving() ? stable + 1 : 0;
  }
  const frame = new Promise((r) => map.once("render", r));   // one clean frame after everything is in
  map.triggerRepaint();
  await Promise.race([frame, sleep(5000)]);
  await sleep(100);
  const b = map.getBounds();
  const c = map.getCanvas();
  const tiles = Object.entries(map.style.tileManagers || map.style.sourceCaches || {}).map(([id, tm]) => {
    const st = {};
    for (const k of tm.getIds()) { const s = tm.getTileByID(k)?.state || "missing"; st[s] = (st[s] || 0) + 1; }
    return { source: id, ...st };
  });
  return {
    bounds: [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()],
    width: c.width, height: c.height, zoom: map.getZoom(),
    tilesLoaded: map.areTilesLoaded(), tiles, errors,
    jpeg: c.toDataURL("image/jpeg", quality),
  };
};
window.bakeReady = true;
</script>`;

const MIME = { ".mjs": "text/javascript", ".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".html": "text/html" };
function serve() {
  const server = http.createServer((req, res) => {
    const url = decodeURIComponent(new URL(req.url, "http://x").pathname);
    if (url === "/__bake.html") { res.writeHead(200, { "content-type": "text/html", "cache-control": "no-store" }); return res.end(PAGE); }
    const file = path.join(ROOT, url);
    if (!file.startsWith(path.join(ROOT, "ui", "observatory", "vendor"))) { res.writeHead(404); return res.end(); }
    fs.readFile(file, (err, buf) => {
      if (err) { res.writeHead(404); return res.end(); }
      res.writeHead(200, { "content-type": MIME[path.extname(file)] || "application/octet-stream", "cache-control": "no-store" });
      res.end(buf);
    });
  });
  return new Promise((r) => server.listen(0, "127.0.0.1", () => r(server)));
}

/* ---------- Chrome over CDP ---------- */
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
async function devtools(port) {
  try { return await (await fetch(`http://127.0.0.1:${port}/json/version`)).json(); } catch { return null; }
}
async function ensureChrome(o) {
  if (await devtools(o.port)) return null;
  const profile = fs.mkdtempSync(path.join(os.tmpdir(), "bake-basemap-chrome-"));
  const proc = spawn(o.chrome, [
    "--headless=new", "--use-angle=metal", "--enable-gpu", "--ignore-gpu-blocklist",
    `--remote-debugging-port=${o.port}`, `--user-data-dir=${profile}`, "--no-first-run", "about:blank",
  ], { stdio: "ignore" });
  for (let i = 0; i < 100 && !(await devtools(o.port)); i++) await sleep(150);
  if (!(await devtools(o.port))) throw new Error(`Chrome did not open DevTools on port ${o.port}`);
  return { proc, profile };
}
async function cdpPage(port) {
  const target = await (await fetch(`http://127.0.0.1:${port}/json/new?about:blank`, { method: "PUT" })).json();
  const ws = new WebSocket(target.webSocketDebuggerUrl);
  await new Promise((r, j) => { ws.addEventListener("open", r); ws.addEventListener("error", j); });
  let id = 0;
  const pending = new Map();
  ws.addEventListener("message", (ev) => {
    const m = JSON.parse(ev.data);
    if (m.id && pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); }
    if (m.method === "Runtime.exceptionThrown") console.error("page exception:", m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
  });
  const send = (method, params = {}) => new Promise((r) => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
  const evaluate = async (expression) => {
    const r = await send("Runtime.evaluate", { expression, awaitPromise: true, returnByValue: true });
    if (r.result?.exceptionDetails) throw new Error(r.result.exceptionDetails.exception?.description || r.result.exceptionDetails.text);
    return r.result?.result?.value;
  };
  const close = async () => { ws.close(); await fetch(`http://127.0.0.1:${port}/json/close/${target.id}`).catch(() => {}); };
  return { send, evaluate, close };
}

/* ---------- main ---------- */
async function main() {
  const o = parseArgs(process.argv.slice(2));
  const f = frame(o.bounds, o.size);
  console.log(`box ${o.bounds.map((v) => v.toFixed(5)).join(", ")} → ${f.width}×${f.height} px @ z${f.zoom.toFixed(3)} (tiles drawn at z${(f.zoom + o.detail).toFixed(3)})`);

  const t0 = Date.now();
  const server = await serve();
  const chrome = await ensureChrome(o);
  const page = await cdpPage(o.port);
  try {
    await page.send("Runtime.enable");
    await page.send("Emulation.setDeviceMetricsOverride", { width: Math.min(f.width, 1600), height: Math.min(f.height, 1200), deviceScaleFactor: 1, mobile: false });
    await page.send("Page.enable");
    await page.send("Page.navigate", { url: `http://127.0.0.1:${server.address().port}/__bake.html` });
    for (let i = 0; i < 100 && !(await page.evaluate("window.bakeReady === true").catch(() => false)); i++) await sleep(100);
    const px = 2 ** o.detail;   // render at zoom + detail with pixelRatio 1/px: same image size, finer tiles
    const tilejson = await (await fetch(OFM)).json();
    const args = { style: albedoStyle({ px, tiles: tilejson.tiles[0] }), width: f.width * px, height: f.height * px, pixelRatio: 1 / px, center: f.center, zoom: f.zoom + o.detail, quality: o.quality };
    const r = await page.evaluate(`window.bake(${JSON.stringify(args)})`);
    if (!r?.jpeg) throw new Error("bake returned no image");
    if (r.errors.length) console.warn("map errors:", r.errors.slice(0, 5));
    if (!r.tilesLoaded) console.warn("WARNING: not all tiles reported loaded", JSON.stringify(r.tiles));
    if (r.width !== f.width || r.height !== f.height) throw new Error(`canvas is ${r.width}×${r.height}, expected ${f.width}×${f.height} (canvas size clamp?)`);

    const out = path.resolve(ROOT, o.out);
    fs.mkdirSync(out, { recursive: true });
    const jpg = Buffer.from(r.jpeg.split(",")[1], "base64");
    fs.writeFileSync(path.join(out, `${o.name}.jpg`), jpg);
    const meta = { bounds: r.bounds.map((v) => +v.toFixed(7)), projection: "mercator", width: r.width, height: r.height, attribution: ATTRIBUTION };
    fs.writeFileSync(path.join(out, `${o.name}.json`), JSON.stringify(meta, null, 2) + "\n");
    console.log(`wrote ${path.relative(ROOT, path.join(out, o.name))}.jpg (${(jpg.length / 1e6).toFixed(2)} MB) + .json`);
    console.log(JSON.stringify(meta));
    console.log(`tiles: ${JSON.stringify(r.tiles)} · ${((Date.now() - t0) / 1000).toFixed(1)} s`);

    if (o.preview) {
      execFileSync("sips", ["-Z", "1200", "-s", "format", "jpeg", path.join(out, `${o.name}.jpg`), "--out", path.resolve(o.preview)], { stdio: "ignore" });
      console.log(`preview ${o.preview}`);
    }
  } finally {
    if (process.env.BAKE_KEEP_PAGE) return;   // debugging: leave the page + server up for inspection
    await page.close();
    server.close();
    if (chrome && !o.keepChrome) {
      chrome.proc.kill();
      await sleep(300);
      fs.rmSync(chrome.profile, { recursive: true, force: true });
    }
  }
}

if (process.argv[1] && path.resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main().catch((e) => { console.error(e); process.exit(1); });
}
