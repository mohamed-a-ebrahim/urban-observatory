# SPDX-FileCopyrightText: 2026 Mohamed Abdelrahman Ebrahim
# SPDX-License-Identifier: MIT

"""Annual PM2.5 per district, from RIVM's official concentration maps (Amsterdam).

Replaces the BBGA PM2.5 figure (DCONPM25: 2023 only, one value per borough) with one
source for every year: RIVM's Grootschalige Concentratiekaarten Nederland (GCN), the
national annual-mean PM2.5 map on a 1 km grid (RD New, EPSG:28992), published per year.

  district value = area-weighted mean of the grid cells under the district's land
                   (gebieden_land.geojson: canals and the IJ are left out — people live on land)

The city-wide figure is not made here: build_app_catalog.py weights the district means by
population (the SDG 11.6.2 convention), so the city and its districts always agree.

RIVM notes that maps from different calculation rounds are not one continuous series
(methods are refined year to year); each year is the map RIVM published for that year.

Inputs:
  https://data.rivm.nl/data/gcn/conc_PM25_<year>.zip     downloaded once into .cache/rivm_gcn/
  city_workspaces/amsterdam/spatial/boundaries/gebieden_land.geojson
Outputs:
  city_workspaces/amsterdam/spatial/air_quality.json       per-district means + method
  city_workspaces/amsterdam/spatial/district_values.csv    VAR_PM25_ANNUAL rows rewritten

Needs: numpy, shapely ≥ 2, pyproj   (pip install numpy shapely pyproj)
Usage: python3 tools/compute_air_quality.py      (then tools/build_app_catalog.py)
"""

import csv
import io
import json
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import shapely
from pyproj import Transformer
from shapely.geometry import box, shape

ROOT = Path(__file__).resolve().parent.parent
SPATIAL = ROOT / "city_workspaces" / "amsterdam" / "spatial"
CACHE = ROOT / ".cache" / "rivm_gcn"
YEARS = [2021, 2022, 2023, 2024, 2025]
URL = "https://data.rivm.nl/data/gcn/{name}.zip"
SOURCE = "RIVM GCN {year} — annual mean PM2.5, 1 km grid; area-weighted mean over the district's land"


def grid(year):
    """the year's PM2.5 grid as (values with NaN for no-data, x of the left edge, y of the top edge, cell size)"""
    CACHE.mkdir(parents=True, exist_ok=True)
    asc = CACHE / f"conc_pm25_{year}.asc"
    if not asc.exists():
        # RIVM spells the file name both ways across years
        for name in (f"conc_PM25_{year}", f"conc_pm25_{year}"):
            try:
                req = urllib.request.Request(URL.format(name=name), headers={"User-Agent": "urban-observatory-demo/1.0"})
                with urllib.request.urlopen(req, timeout=300) as res:
                    data = res.read()
                break
            except urllib.error.HTTPError:
                continue
        else:
            raise SystemExit(f"no RIVM PM2.5 map found for {year}")
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            member = next(n for n in z.namelist() if n.lower() == f"conc_pm25_{year}.asc")
            asc.write_bytes(z.read(member))
    lines = asc.read_text().splitlines()
    head = {k.lower(): float(v) for k, v in (ln.split() for ln in lines[:6])}
    vals = np.array([ln.split() for ln in lines[6:]], dtype=float)
    vals[vals == head["nodata_value"]] = np.nan
    nrows, size = int(head["nrows"]), head["cellsize"]
    return vals, head["xllcorner"], head["yllcorner"] + nrows * size, size


def district_mean(poly, vals, x0, ytop, size):
    """area-weighted mean of the cells the polygon covers (cells without data are left out)"""
    minx, miny, maxx, maxy = poly.bounds
    c0, c1 = int((minx - x0) // size), int((maxx - x0) // size)
    r0, r1 = int((ytop - maxy) // size), int((ytop - miny) // size)
    total = weight = 0.0
    for r in range(r0, r1 + 1):
        for c in range(c0, c1 + 1):
            v = vals[r, c]
            if np.isnan(v):
                continue
            a = poly.intersection(box(x0 + c * size, ytop - (r + 1) * size, x0 + (c + 1) * size, ytop - r * size)).area
            total += v * a
            weight += a
    return total / weight if weight else None


def main():
    to_rd = Transformer.from_crs("EPSG:4326", "EPSG:28992", always_xy=True).transform
    land = json.loads((SPATIAL / "boundaries" / "gebieden_land.geojson").read_text(encoding="utf-8"))
    districts = {f["properties"]["id"]: shapely.transform(shape(f["geometry"]), lambda x, y: to_rd(x, y), interleaved=False)
                 for f in land["features"]}

    result = {}
    for year in YEARS:
        vals, x0, ytop, size = grid(year)
        for did, poly in districts.items():
            m = district_mean(poly, vals, x0, ytop, size)
            if m is not None:
                result.setdefault(did, {})[str(year)] = round(m, 2)
    (SPATIAL / "air_quality.json").write_text(json.dumps({
        "method": "Area-weighted mean of RIVM GCN annual PM2.5 (1 km, EPSG:28992) over each district's land",
        "source": "https://www.rivm.nl/gcn-gdn-kaarten/concentratiekaarten",
        "unit": "ug_m3",
        "districts": result,
    }, indent=2), encoding="utf-8")

    # rewrite the VAR_PM25_ANNUAL rows
    csv_path = SPATIAL / "district_values.csv"
    rows = [r for r in csv.DictReader(csv_path.open(encoding="utf-8")) if r["variable_id"] != "VAR_PM25_ANNUAL"]
    added = 0
    for did, by_year in result.items():
        for year, v in by_year.items():
            rows.append({"period": year, "area_id": did, "variable_id": "VAR_PM25_ANNUAL", "value": v,
                         "quality_status": "validated", "source": SOURCE.format(year=year)})
            added += 1
    rows.sort(key=lambda r: (r["period"], r["area_id"], r["variable_id"]))
    with csv_path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["period", "area_id", "variable_id", "value", "quality_status", "source"])
        w.writeheader()
        w.writerows(rows)
    print(f"{added} VAR_PM25_ANNUAL rows written to {csv_path.name}; air_quality.json written")


if __name__ == "__main__":
    main()
