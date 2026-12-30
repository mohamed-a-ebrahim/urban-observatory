# SPDX-FileCopyrightText: 2026 Mohamed Abdelrahman Ebrahim
# SPDX-License-Identifier: MIT

"""Real-city detail layers for the 3D model's "lenses" (Amsterdam).

Source: OpenFreeMap vector tiles (OpenMapTiles schema, © OpenStreetMap contributors),
zoom 14, no API key. Decoded once at build time — the demo never depends on them live.

Writes city_workspaces/amsterdam/spatial/layers/:
  parks.geojson       public green (park / recreation ground / wood / large lawns), merged
  transit.geojson     metro (subway), tram and rail lines, merged per type (+ tunnel flag)
  stations.geojson    rail & metro stations (points, names)
  buildings/<GEBIED>.json   building footprints with heights, per district, compact:
                      {"o":[lon0,lat0], "b":[[height_m, [x,y,x,y,…], [hole…]…], …]}
                      x/y = integer offsets from o in 1e-5 degrees (≈1 m)

Needs: mapbox-vector-tile, shapely   (pip install mapbox-vector-tile shapely)
Usage:  python3 tools/fetch_amsterdam_layers.py
"""

import gzip
import json
import math
import urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import mapbox_vector_tile as mvt
from shapely.geometry import shape, mapping, Point, Polygon, MultiPolygon, LineString, MultiLineString
from shapely.ops import unary_union, linemerge, transform
from shapely.strtree import STRtree

ROOT = Path(__file__).resolve().parent.parent
SPATIAL = ROOT / "city_workspaces" / "amsterdam" / "spatial"
OUT = SPATIAL / "layers"
CACHE = ROOT / ".cache" / "tiles_z14"   # throwaway tile cache (git-ignored)
Z = 14
TILEJSON = "https://tiles.openfreemap.org/planet"
UA = {"User-Agent": "urban-observatory-demo/1.0 (build-time layer extraction)"}

PARK_SUBCLASSES = {"park", "recreation_ground", "village_green", "dog_park"}
MIN_LAWN_M2 = 2500        # generic grass counts as public green only when large
MIN_PARK_M2 = 1200
MIN_BUILDING_M2 = 30


def get(url, tries=4):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return r.read()
        except (TimeoutError, OSError):
            if attempt == tries - 1:
                raise


def tile_xy(lon, lat):
    n = 2 ** Z
    return (int((lon + 180) / 360 * n),
            int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n))


def tile_to_lonlat(x, y, tx, ty, extent):
    n = 2 ** Z
    lon = (tx + x / extent) / n * 360 - 180
    ty_frac = (ty + 1 - y / extent) / n   # decode() returns y pointing up within the tile
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * ty_frac))))
    return lon, lat


def load_tile(template, tx, ty):
    CACHE.mkdir(parents=True, exist_ok=True)
    f = CACHE / f"{Z}_{tx}_{ty}.pbf"
    if not f.exists():
        f.write_bytes(get(template.format(z=Z, x=tx, y=ty)))
    raw = f.read_bytes()
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    return mvt.decode(raw)


def m2(geom_ll, lat0):
    kx = math.cos(math.radians(lat0)) * 111320
    return transform(lambda x, y, z=None: (x * kx, y * 110574), geom_ll).area


def main():
    land = json.loads((SPATIAL / "boundaries" / "gebieden_land.geojson").read_text(encoding="utf-8"))
    districts = [(f["properties"]["id"], shape(f["geometry"])) for f in land["features"]]
    city = unary_union([g for _, g in districts])
    x0, y0, x1, y1 = city.bounds
    lat0 = (y0 + y1) / 2
    tree = STRtree([g for _, g in districts])

    template = json.loads(get(TILEJSON))["tiles"][0]
    ax, ay = tile_xy(x0, y1)
    bx, by = tile_xy(x1, y0)
    tiles = [(tx, ty) for tx in range(ax, bx + 1) for ty in range(ay, by + 1)]
    print(f"{len(tiles)} tiles at z{Z}")
    with ThreadPoolExecutor(4) as pool:
        decoded = list(pool.map(lambda t: (t, load_tile(template, *t)), tiles))

    parks, lines, stations = [], defaultdict(list), {}
    buildings = defaultdict(list)

    for (tx, ty), d in decoded:
        def ll(geom, layer):
            ext = d[layer].get("extent", 4096)
            return transform(lambda x, y, z=None: tile_to_lonlat(x, y, tx, ty, ext), shape(geom))

        for f in d.get("landcover", {}).get("features", []):
            p = f["properties"]
            if p.get("class") == "wood" or p.get("subclass") in PARK_SUBCLASSES or (p.get("class") == "grass" and p.get("subclass") == "grass"):
                g = ll(f["geometry"], "landcover")
                if p.get("subclass") == "grass" and m2(g, lat0) < MIN_LAWN_M2:
                    continue
                parks.append(g)
        for f in d.get("transportation", {}).get("features", []):
            p = f["properties"]
            kind = p.get("subclass") if p.get("class") == "transit" else ("rail" if p.get("class") == "rail" and p.get("subclass") == "rail" else None)
            if kind in ("subway", "tram", "light_rail", "rail"):
                kind = "subway" if kind == "light_rail" else kind
                lines[(kind, p.get("brunnel") == "tunnel")].append(ll(f["geometry"], "transportation"))
        for f in d.get("poi", {}).get("features", []):
            p = f["properties"]
            if p.get("class") == "railway" and p.get("subclass") in ("station", "subway", "halt"):
                g = ll(f["geometry"], "poi")
                key = (p.get("name") or "", p.get("subclass"))
                stations.setdefault(key, (g, p))
        for f in d.get("building", {}).get("features", []):
            p = f["properties"]
            if p.get("hide_3d"):
                continue
            h = float(p.get("render_height") or 6)
            g = ll(f["geometry"], "building")
            for poly in (g.geoms if isinstance(g, MultiPolygon) else [g]):
                if not poly.is_valid or m2(poly, lat0) < MIN_BUILDING_M2:
                    continue
                c = poly.representative_point()
                for i in tree.query(c):
                    if districts[i][1].contains(c):
                        buildings[districts[i][0]].append((h, poly.simplify(0.000008)))
                        break

    OUT.mkdir(parents=True, exist_ok=True)
    rnd = lambda g: json.loads(json.dumps(mapping(g)), parse_float=lambda s: round(float(s), 5))

    # parks: merge tile pieces, keep inside the city's land, drop crumbs
    merged = unary_union(parks).intersection(city).simplify(0.00002)
    parts = [g for g in (merged.geoms if hasattr(merged, "geoms") else [merged]) if isinstance(g, Polygon) and m2(g, lat0) >= MIN_PARK_M2]
    (OUT / "parks.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": [
        {"type": "Feature", "properties": {}, "geometry": rnd(g)} for g in parts]}, separators=(",", ":")), encoding="utf-8")

    feats = []
    for (kind, tunnel), segs in sorted(lines.items()):
        ml = linemerge(unary_union(segs)).simplify(0.00003)
        ml = ml.intersection(city.buffer(0.01))
        if ml.is_empty:
            continue
        feats.append({"type": "Feature", "properties": {"kind": kind, "tunnel": tunnel}, "geometry": rnd(ml)})
    (OUT / "transit.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats}, separators=(",", ":")), encoding="utf-8")

    st = [{"type": "Feature", "properties": {"name": k[0], "kind": k[1]}, "geometry": rnd(g)}
          for k, (g, p) in stations.items() if city.buffer(0.003).contains(g)]
    (OUT / "stations.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": st}, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")

    bdir = OUT / "buildings"
    bdir.mkdir(exist_ok=True)
    total = 0
    for gid, items in buildings.items():
        lon0, lat0d = items[0][1].bounds[0], items[0][1].bounds[1]
        q = lambda ring: [v for x, y in ring.coords[:-1] for v in (round((x - lon0) * 1e5), round((y - lat0d) * 1e5))]
        rows = [[round(h, 1), q(poly.exterior), *[q(r) for r in poly.interiors]] for h, poly in items if len(poly.exterior.coords) >= 4]
        (bdir / f"{gid}.json").write_text(json.dumps({"o": [round(lon0, 6), round(lat0d, 6)], "b": rows}, separators=(",", ":")), encoding="utf-8")
        total += len(rows)

    print(f"parks {len(parts)}, transit lines {len(feats)}, stations {len(st)}, buildings {total} in {len(buildings)} districts -> {OUT}")


if __name__ == "__main__":
    main()
