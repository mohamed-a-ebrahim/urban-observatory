# SPDX-FileCopyrightText: 2026 Mohamed Abdelrahman Ebrahim
# SPDX-License-Identifier: MIT

"""Road traffic deaths in Amsterdam per year, from Statistics Netherlands (CBS).

CBS counts everyone who died within 30 days of a road accident that happened inside the
municipality (residents or not), from the cause-of-death register linked to police accident
records. The figures come from CBS's custom table for the Amsterdam transport region
("Personen overleden in het verkeer in vervoerregio Amsterdam, 2014-2025", May 2026):
Table 1, row "Subregio Amsterdam" — the municipality of Amsterdam, Weesp included for the
years before the March 2022 merger. (Its five-year sums from 2018 on equal the
municipality's row in Table 2, which is how the row is checked below.)

City level only: 15–25 deaths a year spread over 25 districts would rank districts on
noise, so no district values are written.

Output: city_workspaces/amsterdam/city_values.csv   period × city-wide variable
        (build_app_catalog.py adds these to the city's district totals)

Usage:  python3 tools/fetch_amsterdam_traffic_deaths.py      (then tools/build_app_catalog.py)
"""

import csv
import io
import re
import urllib.request
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "city_workspaces" / "amsterdam" / "city_values.csv"
URL = "https://www.cbs.nl/-/media/_excel/2026/21/vervoerregio-amsterdam_2014-2025.xlsx"
PERIODS = [2021, 2022, 2023, 2024, 2025]
SOURCE = "CBS — road traffic deaths in the municipality of Amsterdam {year} (maatwerk vervoerregio Amsterdam 2014–2025)"
NS = {"s": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
REL = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"


def column(ref):
    """'C12' → 2"""
    n = 0
    for ch in re.match(r"[A-Z]+", ref).group():
        n = n * 26 + ord(ch) - 64
    return n - 1


def sheets(xlsx):
    """{sheet name: rows of cell values} from an .xlsx, standard library only"""
    z = zipfile.ZipFile(io.BytesIO(xlsx))
    shared = []
    if "xl/sharedStrings.xml" in z.namelist():
        for si in ET.fromstring(z.read("xl/sharedStrings.xml")).findall("s:si", NS):
            shared.append("".join(t.text or "" for t in si.iter(f"{{{NS['s']}}}t")))
    rels = {r.get("Id"): r.get("Target") for r in ET.fromstring(z.read("xl/_rels/workbook.xml.rels"))}
    out = {}
    for sh in ET.fromstring(z.read("xl/workbook.xml")).find("s:sheets", NS):
        target = rels[sh.get(REL)].lstrip("/")
        path = target if target.startswith("xl/") else f"xl/{target}"
        rows = []
        for row in ET.fromstring(z.read(path)).iter(f"{{{NS['s']}}}row"):
            cells = {}   # column index → value (empty columns are skipped, so keep positions)
            for c in row.findall("s:c", NS):
                v = c.find("s:v", NS)
                text = v.text if v is not None else "".join(t.text or "" for t in c.iter(f"{{{NS['s']}}}t"))
                if text:
                    cells[column(c.get("r"))] = shared[int(text)] if c.get("t") == "s" else text
            rows.append(cells)
        out[sh.get("name")] = rows
    return out


def main():
    req = urllib.request.Request(URL, headers={"User-Agent": "urban-observatory-demo/1.0"})
    with urllib.request.urlopen(req, timeout=120) as res:
        book = sheets(res.read())
    label = lambda r: r[min(r)].strip() if r else ""
    t1 = book["Tabel 1"]
    head = next(r for r in t1 if label(r) == "Regio")
    row = next(r for r in t1 if label(r).startswith("Subregio Amsterdam"))
    deaths = {int(float(head[c])): int(float(row[c])) for c in head if c != min(head)}

    # check: the municipality's five-year sums in Table 2 match this row — for the spans from
    # 2018 on (the two earliest differ by 2 deaths in 2016–2017, before the years used here)
    t2 = book["Tabel 2"]
    head2 = next(r for r in t2 if label(r) == "Gemeente")
    ams = next(r for r in t2 if re.fullmatch(r"Amsterdam\*?", label(r)))
    for span, total in ((head2[c], ams[c]) for c in head2 if c != min(head2)):
        a, b = (int(x) for x in span.split("-"))
        if a < 2018:
            continue
        assert sum(deaths[y] for y in range(a, b + 1)) == int(float(total)), f"{span}: table 1 and table 2 disagree"

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=["period", "variable_id", "value", "quality_status", "source"])
        w.writeheader()
        for y in PERIODS:
            w.writerow({"period": y, "variable_id": "VAR_TRAFFIC_FATALITIES", "value": deaths[y],
                        "quality_status": "validated", "source": SOURCE.format(year=y)})
    print("traffic deaths:", {y: deaths[y] for y in PERIODS}, "->", OUT.relative_to(ROOT))


if __name__ == "__main__":
    main()
