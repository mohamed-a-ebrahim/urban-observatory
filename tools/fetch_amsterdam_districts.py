# SPDX-FileCopyrightText: 2026 Mohamed Abdelrahman Ebrahim
# SPDX-License-Identifier: MIT

"""Fetch Amsterdam's 25 districts ("gebieden") + their official statistics.

Sources (open data, no key):
  - boundaries   maps.amsterdam.nl open_geodata  (INDELING_GEBIED, WGS84)
  - statistics   api.data.amsterdam.nl/v1/bbga   (Basisbestand Gebieden Amsterdam, OIS)

Writes (file-first inputs for tools/build_app_catalog.py):
  city_workspaces/amsterdam/spatial/boundaries/gebieden.geojson        district boundaries (incl. water)
  city_workspaces/amsterdam/spatial/boundaries/gebieden_land.geojson   the same districts with water cut out
                                                                       (canals, IJ) — the 3D city model's blocks
  city_workspaces/amsterdam/spatial/district_values.csv           period × district × variable

Variable mapping (BBGA → observatory variable):
  BEVTOTAAL        → VAR_POP_TOTAL                persons
  ORLAND (ha)      → VAR_URBAN_AREA_SQKM          ha / 100
  ORPUBGROEN (ha)  → VAR_GREEN_SPACE_SQM          ha × 10,000
  BEVHUISHOUDENHH  → VAR_HOUSEHOLDS_TOTAL         households
  DCONPM25         → VAR_PM25_ANNUAL              borough (stadsdeel) value, applied to its districts —
                                                  2023 only; tools/compute_air_quality.py rewrites these rows
                                                  from RIVM's yearly 1 km maps (run it after this script)
  VKOV_R (1–10)    → VAR_POP_PT_ACCESS            placeholder only — tools/compute_transit_access.py
                                                  rewrites these rows from real stop locations
                                                  (run it after this script). Fallback here:
                     share of residents = 0.45 + 0.07 × (score − 5), clamped to [0.35, 0.97]

Usage:  python3 tools/fetch_amsterdam_districts.py
"""

import csv
import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SPATIAL = ROOT / "city_workspaces" / "amsterdam" / "spatial"
PERIODS = [2021, 2022, 2023, 2024, 2025]

BOUNDARIES_URL = "https://maps.amsterdam.nl/open_geodata/geojson_lnglat.php?KAARTLAAG=INDELING_GEBIED&THEMA=gebiedsindeling"
LAND_URL = "https://maps.amsterdam.nl/open_geodata/geojson_lnglat.php?KAARTLAAG=INDELING_GEBIED_EXWATER&THEMA=gebiedsindeling"
BBGA_URL = "https://api.data.amsterdam.nl/v1/bbga/kerncijfers/?indicatorDefinitieId={code}&_pageSize=20000&_format=json"

# Arabic display names (transliterations) for the 25 gebieden
NAMES_AR = {
    "GA01": "سنتروم الغربي", "GA02": "سنتروم الشرقي", "GE03": "وستربارك", "GE04": "بوس إن لومر",
    "GE05": "أود-وست ودي بارسيس", "GF06": "سلوترديك نيو-وست", "GF07": "خويزنفيلد وسلوترمير",
    "GF08": "أوسدورب", "GF09": "دي آكر وسلوتن", "GF10": "سلوترفارت", "GK11": "أود-زاود",
    "GK12": "باوتنفلدرت وزاودآس", "GK13": "دي بايب وريفيرنبورت", "GM14": "أود-أوست",
    "GM15": "الحي الإندونيسي والميناء الشرقي", "GM16": "فاترخرافسمير", "GM17": "آيبورخ وزيبورخ",
    "GN18": "نورد الغربي", "GN19": "أود-نورد", "GN20": "نورد الشرقي", "GT21": "بايلمر الغربي",
    "GT22": "بايلمر المركز", "GT23": "بايلمر الشرقي", "GT24": "خاسبردام", "GS25": "فيسب ودريموند",
}
BOROUGHS_AR = {
    "Centrum": "المركز", "West": "الغرب", "Nieuw-West": "الغرب الجديد", "Zuid": "الجنوب",
    "Oost": "الشرق", "Noord": "الشمال", "Zuidoost": "الجنوب الشرقي", "Weesp": "فيسب",
}

SRC = "Gemeente Amsterdam — OIS BBGA"


def get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "urban-observatory-demo/1.0"})
    with urllib.request.urlopen(req, timeout=120) as res:
        return json.load(res)


def round_coords(coords, nd=5):
    if isinstance(coords[0], (int, float)):
        return [round(coords[0], nd), round(coords[1], nd)]
    return [round_coords(c, nd) for c in coords]


def bbga(code):
    rows = get_json(BBGA_URL.format(code=code))["_embedded"]["kerncijfers"]
    out = {}
    for r in rows:
        if r.get("waarde") is None:
            continue
        out[(r["gebiedcode15"], int(r["jaar"]))] = float(r["waarde"])
    return out


def nearest(series, area, year):
    """value for (area, year), else the closest available year for that area"""
    if (area, year) in series:
        return series[(area, year)], year
    years = sorted(y for (a, y) in series if a == area)
    if not years:
        return None, None
    y = min(years, key=lambda y: (abs(y - year), -y))
    return series[(area, y)], y


def main():
    geo = get_json(BOUNDARIES_URL)
    features, districts = [], []
    for f in geo["features"]:
        p = f["properties"]
        code = p["Gebiedcode"]
        districts.append((code, p["Stadsdeelcode"], p["Stadsdeel"]))
        features.append({
            "type": "Feature",
            "id": len(features) + 1,
            "properties": {
                "id": code,
                "name_en": p["Gebied"],
                "name_ar": NAMES_AR.get(code, p["Gebied"]),
                "borough_en": p["Stadsdeel"],
                "borough_ar": BOROUGHS_AR.get(p["Stadsdeel"], p["Stadsdeel"]),
                "area_m2": p.get("Oppervlakte_m2"),
            },
            "geometry": {"type": f["geometry"]["type"], "coordinates": round_coords(f["geometry"]["coordinates"])},
        })
    (SPATIAL / "boundaries").mkdir(parents=True, exist_ok=True)
    with open(SPATIAL / "boundaries" / "gebieden.geojson", "w", encoding="utf-8") as fh:
        json.dump({"type": "FeatureCollection", "name": "amsterdam_gebieden", "features": features},
                  fh, ensure_ascii=False, separators=(",", ":"))

    land_geo = get_json(LAND_URL)
    land_features = [{
        "type": "Feature",
        "properties": {"id": f["properties"]["Gebiedcode"]},
        "geometry": {"type": f["geometry"]["type"], "coordinates": round_coords(f["geometry"]["coordinates"])},
    } for f in land_geo["features"]]
    with open(SPATIAL / "boundaries" / "gebieden_land.geojson", "w", encoding="utf-8") as fh:
        json.dump({"type": "FeatureCollection", "name": "amsterdam_gebieden_land", "features": land_features},
                  fh, ensure_ascii=False, separators=(",", ":"))

    pop, land, green, hh, pm25, ov = (bbga(c) for c in ("BEVTOTAAL", "ORLAND", "ORPUBGROEN", "BEVHUISHOUDENHH", "DCONPM25", "VKOV_R"))

    rows = []
    def add(period, area, vid, value, quality, source):
        rows.append({"period": period, "area_id": area, "variable_id": vid,
                     "value": round(value, 4), "quality_status": quality, "source": source})

    for year in PERIODS:
        for code, borough_code, _ in districts:
            if (code, year) in pop:
                add(year, code, "VAR_POP_TOTAL", pop[(code, year)], "validated", f"{SRC} BEVTOTAAL {year}")
            if (code, year) in hh:
                add(year, code, "VAR_HOUSEHOLDS_TOTAL", hh[(code, year)], "validated", f"{SRC} BEVHUISHOUDENHH {year}")
            if (code, year) in land:
                add(year, code, "VAR_URBAN_AREA_SQKM", land[(code, year)] / 100, "validated", f"{SRC} ORLAND {year}")
            if (code, year) in green:
                add(year, code, "VAR_GREEN_SPACE_SQM", green[(code, year)] * 10000, "validated", f"{SRC} ORPUBGROEN {year}")
            if (borough_code, year) in pm25:
                add(year, code, "VAR_PM25_ANNUAL", pm25[(borough_code, year)], "validated", f"{SRC} DCONPM25 {year} (stadsdeel {borough_code})")
            score, src_year = nearest(ov, code, year)
            if score is not None and (code, year) in pop:
                share = min(0.97, max(0.35, 0.45 + 0.07 * (score - 5)))
                add(year, code, "VAR_POP_PT_ACCESS", pop[(code, year)] * share, "estimated",
                    f"Illustrative estimate from {SRC} VKOV_R {src_year} (PT supply rating {score})")

    with open(SPATIAL / "district_values.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["period", "area_id", "variable_id", "value", "quality_status", "source"])
        w.writeheader()
        w.writerows(rows)

    print(f"{len(features)} districts, {len(rows)} values for {PERIODS[0]}–{PERIODS[-1]} -> {SPATIAL}")


if __name__ == "__main__":
    main()
