# SPDX-FileCopyrightText: 2026 Mohamed Abdelrahman Ebrahim
# SPDX-License-Identifier: MIT

"""Ground layers for the "simulation" view (the realistic city twin) — Amsterdam.

Reads the same OpenFreeMap z14 tiles as tools/fetch_amsterdam_layers.py (© OpenStreetMap
contributors; downloaded once into .cache/tiles_z14, reused here — run that script first).

Writes city_workspaces/amsterdam/spatial/layers/twin/ (compact, integer 1e-5° offsets from "o"):
  roads.json   {"o":[lon0,lat0], "r":[[class, bridge, [x,y,x,y,…]], …]}
               class 0 motorway/trunk · 1 primary · 2 secondary · 3 tertiary · 4 minor
  water.json   {"o":…, "p":[[[x,y,…], [hole…]…], …]}   rivers, canals, lakes (the IJ included)
  green.json   {"o":…, "p":[[kind, [x,y,…], [hole…]…], …]}   kind 0 lawn/park · 1 wood

Needs: mapbox-vector-tile, shapely
Usage:  python3 tools/fetch_amsterdam_twin.py
"""

import json
import math
from collections import defaultdict
from pathlib import Path

from shapely.geometry import shape, box, Polygon, MultiPolygon, LineString, MultiLineString
from shapely.ops import unary_union, linemerge, transform

from fetch_amsterdam_layers import SPATIAL, OUT, Z, CACHE, TILEJSON, get, tile_xy, load_tile, tile_to_lonlat, m2

TWIN = OUT / "twin"
ROAD_CLASS = {"motorway": 0, "trunk": 0, "primary": 1, "secondary": 2, "tertiary": 3, "minor": 4}
MIN_WATER_M2 = 150
MIN_GREEN_M2 = 1500


def main():
    land = json.loads((SPATIAL / "boundaries" / "gebieden.geojson").read_text(encoding="utf-8"))
    city = unary_union([shape(f["geometry"]) for f in land["features"]])
    x0, y0, x1, y1 = city.bounds
    lat0 = (y0 + y1) / 2
    clip = box(x0 - 0.01, y0 - 0.006, x1 + 0.01, y1 + 0.006)

    template = json.loads(get(TILEJSON))["tiles"][0]
    ax, ay = tile_xy(x0, y1)
    bx, by = tile_xy(x1, y0)
    tiles = [(tx, ty) for tx in range(ax, bx + 1) for ty in range(ay, by + 1)]
    missing = [t for t in tiles if not (CACHE / f"{Z}_{t[0]}_{t[1]}.pbf").exists()]
    if missing:
        print(f"{len(missing)} tiles not cached yet — fetching")
    roads = defaultdict(list)
    water, green = [], defaultdict(list)

    for tx, ty in tiles:
        d = load_tile(template, tx, ty)

        def ll(geom, layer):
            ext = d[layer].get("extent", 4096)
            return transform(lambda x, y, z=None: tile_to_lonlat(x, y, tx, ty, ext), shape(geom))

        for f in d.get("transportation", {}).get("features", []):
            p = f["properties"]
            cls = ROAD_CLASS.get(p.get("class"))
            if cls is None or p.get("brunnel") == "tunnel" or f["geometry"]["type"] not in ("LineString", "MultiLineString"):
                continue
            roads[(cls, p.get("brunnel") == "bridge")].append(ll(f["geometry"], "transportation"))
        for f in d.get("water", {}).get("features", []):
            if f["geometry"]["type"] in ("Polygon", "MultiPolygon"):
                water.append(ll(f["geometry"], "water"))
        for f in d.get("landcover", {}).get("features", []):
            p = f["properties"]
            if p.get("class") not in ("grass", "wood") or f["geometry"]["type"] not in ("Polygon", "MultiPolygon"):
                continue
            green[1 if p.get("class") == "wood" else 0].append(ll(f["geometry"], "landcover"))

    TWIN.mkdir(parents=True, exist_ok=True)
    lon0, lat0o = round(x0 - 0.01, 5), round(y0 - 0.006, 5)
    q = lambda coords: [v for x, y in coords for v in (round((x - lon0) * 1e5), round((y - lat0o) * 1e5))]

    # roads: merge tile pieces per class so lines run continuously
    rows = []
    for (cls, bridge), segs in sorted(roads.items()):
        merged = linemerge(unary_union(segs)).intersection(clip).simplify(0.00001)
        for ln in (merged.geoms if hasattr(merged, "geoms") else [merged]):
            if isinstance(ln, LineString) and len(ln.coords) >= 2:
                rows.append([cls, 1 if bridge else 0, q(ln.coords)])
    (TWIN / "roads.json").write_text(json.dumps({"o": [lon0, lat0o], "r": rows}, separators=(",", ":")), encoding="utf-8")

    def polys(geoms, min_m2, tol):
        merged = unary_union(geoms).intersection(clip).simplify(tol)
        out = []
        for g in (merged.geoms if hasattr(merged, "geoms") else [merged]):
            if isinstance(g, Polygon) and not g.is_empty and m2(g, lat0) >= min_m2:
                out.append([q(g.exterior.coords[:-1]), *[q(r.coords[:-1]) for r in g.interiors]])
        return out

    wp = polys(water, MIN_WATER_M2, 0.000008)
    (TWIN / "water.json").write_text(json.dumps({"o": [lon0, lat0o], "p": wp}, separators=(",", ":")), encoding="utf-8")

    gp = []
    for kind, geoms in sorted(green.items()):
        gp += [[kind, *p] for p in polys(geoms, MIN_GREEN_M2, 0.00001)]
    (TWIN / "green.json").write_text(json.dumps({"o": [lon0, lat0o], "p": gp}, separators=(",", ":")), encoding="utf-8")

    sizes = {f.name: f"{f.stat().st_size / 1e6:.1f}MB" for f in TWIN.iterdir()}
    print(f"roads {len(rows)}, water {len(wp)}, green {len(gp)} -> {TWIN}  {sizes}")


if __name__ == "__main__":
    main()
