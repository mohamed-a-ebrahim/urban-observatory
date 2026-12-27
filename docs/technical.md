# How Urban Observatory works

[Setup and contribution guide](../README.md) · [Arabic documentation](../DOCUMENTATION.md) · [Use your own city](city.md)

Urban Observatory is a bilingual, browser-based application for turning a program of indicators into data requests, values, results and reports. A city chooses its indicators from the catalog. The application collects their shared inputs, tracks assignments to agencies and recalculates results locally as values change.

**Amsterdam is a worked example.** The Observatory's figures are not official statistics of the municipality. Three separate questions matter when reading a result.

- **Method** — Where did the formula come from?
- **Origin** — Did a provider publish this value, did the Observatory calculate it, or did someone edit it?
- **Quality** — How reliable are the supplied inputs?

For example, the local public transport indicator uses an Observatory formula. Its Amsterdam input is a computed estimate. The population used in that estimate comes from published district statistics.

## Run, check and package

Start in the repository root. Use Node 24 for the recommended setup and Python 3.10 or newer for the Python tools and tests. Use the Python launcher for your platform (`py -3` on Windows in place of `python3`). The application already includes its generated data, local fonts, three.js and MapLibre GL JS. There is no package installation or compilation step for serving it.

```sh
node tools/serve.mjs
```

Open [the local application](http://127.0.0.1:8780/). ES modules and data requests need HTTP. Opening the HTML file directly can block them. Use a browser with import maps, `DecompressionStream`, `structuredClone` and WebGL 2 for the 3D views. The interactive geographic map requests OpenFreeMap vector tiles. The simulation uses local layers and a baked basemap.

Run these checks from a second terminal.

```sh
python3 -m unittest discover -s tests
node --test tests/js/*.test.mjs
node tests/smoke.mjs
python3 tools/package_site.py
node tests/smoke.mjs --dir dist/observatory_site
```

- Python checks the built catalog, formula references, language fields, method labels, seed records and district boundaries.
- Node tests cover calculations, charts, routing, migrations, workspace behavior and source attribution.
- The smoke test serves the selected directory itself and drives headless Chrome through DevTools. It exercises navigation, language and theme choices, sources, reports, the simulation and WebGL context loss. Use the recommended Node 24 setup. The launcher needs the global WebSocket available in Node 22 or newer. Set `CHROME` to the browser executable if automatic discovery fails. The browser discovery paths and Metal graphics flag are Mac-specific. A browser run on a different graphics stack can require changes to the launcher.

### Static hosting

`tools/package_site.py` checks for required files and **replaces** `dist/observatory_site/`. Its optional `--out` argument also replaces the destination directory. Use a dedicated output directory. The script copies the existing site without rebuilding data. It skips the plain catalog, design notes, dotfiles, source maps and common OS files.

Serve the contents of the output directory with `index.html` at the site root. Serve JavaScript with a module-compatible MIME type and `data/catalog.bin` as binary bytes. The application performs gzip decompression itself. Sending the stored file with an extra `Content-Encoding: gzip` declaration can cause the browser to decompress it before the application reads it.

Hash routes work on static hosts. On Netlify, `_redirects` additionally forces a 404 for `/data/catalog.json`, redirects license aliases and falls back to the app for unmatched paths. The compressed catalog is readable by anyone with the site.

Keep [the fixed license address](https://obs.autos/LICENSE.txt) available. The root [LICENSE](../LICENSE) and `ui/observatory/LICENSE.txt` carry the same text. The package also requires `THIRD-PARTY-NOTICES.txt`, both font licenses in `assets/fonts/`, the library licenses in `vendor/`, and the JSON and text source registers. MIT covers the application code, its data-building tools and the Observatory's own `OBS-*` indicators as described in the license. City and map data, UN material, fonts and bundled libraries retain their respective terms. See [Sources](https://obs.autos/#/sources) and [third-party notices](../ui/observatory/THIRD-PARTY-NOTICES.txt).

## Runtime architecture

The site lives in `ui/observatory/`. Paths in the next table are relative to that directory.

| Module | Responsibility |
| --- | --- |
| `index.html`, `js/app.js` | Set the initial language and theme, load reference data and the workspace, build the shell and mount screens in `#view`. |
| `js/core/router.js` | Parse and format hash routes. A screen's identity is its name, ID and tab. Query changes preserve scroll position. |
| `js/core/data.js` | Fetch and decompress `data/catalog.bin`, then index indicators, variables, owners, frameworks and domains by ID. |
| `js/core/store.js`, `migrate.js` | Load, migrate, merge, edit, save and exchange city records. Resolve the current period and area. |
| `js/core/engine.js`, `series.js` | Evaluate expressions, summarize results and calculate changes across periods. |
| `js/core/sources.js`, `js/ui/provenance.js` | Resolve value origins, methodology differences and comparison notes, then render their labels and links. |
| `js/core/i18n.js`, `js/ui/dom.js`, `js/ui/charts.js` | Translate labels, select bilingual fields, build controls and dialogs, and draw SVG charts. |
| `js/views/` | Home, story, presentation, catalog, indicator details, cities, comparison and sources. |
| `js/views/city/` | Workspace shell in `index.js`, shared helpers and separate dashboard, program, assignment, data entry, map and report modules. |

A view may return a DOM node or an object with `el`, `update(route)` and `destroy()`. Store and query changes can update a live map in place. The shell remounts ordinary views and calls the previous view's cleanup hook when replacing it.

A link such as `#/city/amsterdam/dashboard?period=2025&area=GA01&sub=results` selects a screen and its scope. A link does not carry a local workspace. Another browser needs the same city and data to reproduce the result.

### Language, theme and presentation

English and the dark theme are the first-visit defaults. A language parameter **before** the hash, such as `/?lang=ar#/catalog`, takes precedence over the stored language. The browser stores preferences in `uo_lang` and `uo_theme`. Arabic uses right-to-left layout and keeps the English indicator name below the Arabic name in the catalog. English uses left-to-right layout.

Add dictionary entries as `[Arabic, English]` pairs in `js/core/i18n.js`. Use `t()` for interface text and `pick()` for bilingual records. Check both directions after changing labels. The typography comes from local Cairo and Inter files. Edit `css/fonts.css` for font declarations and `css/tokens.css` for colors, including the dark theme's three slate surfaces and indigo accent. Component, screen and print rules are in `css/`. The independent project's link to other GeoVya Lab experiments is in `js/ui/lab.js`.

## Catalog and methods

The catalog contains **263 indicators with executable formulas** using 389 variables, 28 domains, 34 units and 16 owner types. Of these indicators, 249 belong to UN SDG Global, four to UN-Habitat's Global Urban Monitoring Framework and ten to the local program. A catalog entry can have an executable expression while a city lacks the data to run it.

An indicator has an internal `id`, display `code`, bilingual names, definition fields (empty for 231 entries), framework, domain, unit, status, goal and SDG target fields, variable IDs, owner type, evidence, confidence and a formula. A variable carries its ID, bilingual names, unit, data type, owner type and role (`numerator`, `denominator`, `measure` or `component`). An owner type describes who might supply a value. The city assigns a specific agency.

The ten local entries have status `operational`. The 253 framework entries have status `ready`. The builder also supports `indexed` entries without expressions. There are currently none.

| Formula evidence | Count | Meaning |
| --- | ---: | --- |
| `official_metadata` | 189 | Uses official metadata or was checked against the documented method. |
| `proxy` | 12 | Uses a substitute measure that differs from the official method. |
| `title_derived` | 52 | Inferred from the title and awaiting human review. Some official methods involve models, composites or country counts beyond the expression language. |
| `observatory` | 10 | A local formula written for this project. |

The proxies include the two UMF measures for drinking water quality and renewable energy, SDG 1.5.3, 3.2.1, 3.3.4, 3.4.2, 3.9.1, 3.9.3, 3.a.1 and 11.b.2, and disaster loss measures 1.5.2 and 11.5.2. The latter two use local or national GDP where the official denominator is global GDP. The builder rejects a proxy classification paired with a different evidence label.

Confidence (`high`, `medium` or `low`) describes the method separately from a value's quality. Review title-derived expressions against the official method before using them for official reporting. For selected local indicators, `un_counterpart` in `data/indicators.json` becomes `near_un` in the catalog. Indicator pages and reports explain the differences, including city-specific notes.

### Calculation rules

The engine reads a JSON expression tree. Numbers are literals, strings reference variable IDs and objects contain an operation and arguments. For example, this expression returns population per square kilometre before rounding.

```json
{
  "op": "divide",
  "args": ["VAR_POP_TOTAL", "VAR_URBAN_AREA_SQKM"]
}
```

Supported operations are `value`, `add`, `subtract`, `multiply`, `divide`, `round` and `completeness_pct`. The evaluator does not execute arbitrary code. An absent record, null value or `missing` quality blocks ordinary calculations. Zero is a valid value. Division by zero also returns no result and may leave the missing-variable list empty. A missing expression produces `not_computable`.

Computed quality takes the worst input in the order `validated`, `estimated`, `pending`, `missing`. A completeness calculation can return a percentage even when quality is `missing`. Two percentages have different denominators.

- `completeness_pct` counts usable input records among the formula's references that the program requires. It falls back to all its references if none overlap.
- `computeCity` reports the rounded share of computable program indicators that returned results. It also groups results by domain, counts input qualities, collects missing variable IDs and summarizes agency submissions.

`targetProgress` returns a fraction from zero to one for directional baseline-to-target progress or a target band. A value inside the band earns full progress. Missing inputs or an unusable directional baseline and target can yield null.

## Workspace and persistence

`uo_workspace` in local storage holds a version 2 workspace with a `cities` array. The store checks the legacy `uo_workspace_v1` key and migrates older records. Each city has an ID, bilingual names and country fields, population, targets, an indicator program, agencies and these dimensions.

| Field | Shape |
| --- | --- |
| `periods` | Ordered strings such as `["2024", "2025"]`. |
| `areas` | Records with `id`, `level`, `parent` and bilingual names. The implicit whole-city ID is `city`. |
| `assignments[period][variableId]` | Agency ID, request status, due date and note. |
| `values[period][areaId][variableId]` | Numeric value or null, quality, source and updated date. |

`cityView(city, period, area)` exposes one slice to `computeCity(view, indicator)`. Unknown periods fall back to the latest and unknown areas to the whole city. The map handles its own district selection. District and city values are separate stored records. Editing a district does not recalculate the stored city totals.

`programVariables` deduplicates required inputs. The completeness indicator adds no extra requirements when other indicators already define them. Removing an indicator can delete assignments and values no remaining indicator references across **all periods and areas**. Export a copy first.

Request states are `not_started`, `requested`, `received`, `validated` and `approved`. Assigning an agency can mark a request as requested. A city-wide submission can advance it to received. District edits leave request status unchanged. Tracking a request sends no message to an agency.

The builder hashes the seed content to create a revision. When it changes, the store adds absent seed cities and refreshes untouched examples. Edited seed cities keep local changes but can receive updated map configuration and source descriptions for matching figures. Newly created cities remain local. Storage errors can leave changes in memory only. Export each city to JSON before clearing site data, resetting the workspace or changing browser origins.

Import accepts current and legacy exports. An ID collision creates a copy. Files can include the source register, but the application uses its own shipped register and preserves a recognized origin in `source_city`. Map layer URLs in an export still require the corresponding hosted files.

## Reading the Amsterdam example

The seed includes a sandbox for practice and Amsterdam with 25 districts over 2021–2025. Amsterdam's program contains all ten local indicators. Five have district results in every year — population, density, public transport access, green space per person and annual PM2.5. Six of ten starter variables are usable, so input completeness is 60%. Counting that result, six of ten indicators also compute. The two ratios can diverge after edits.

Basic housing services, waste collection and safe water lack the necessary shares in this example. The fourth gap, road deaths, has city-wide CBS figures in `city_workspaces/amsterdam/city_values.csv` for manual entry. The build excludes those figures by default.

### Sources and comparability

Open `#/sources` or jump directly to a record such as `#/sources/VAR_PM25_ANNUAL`. The source register starts at `city_workspaces/amsterdam/sources.json`. Each input records the provider, dataset, provider code, name, addresses, retrieval date and license references. Use `null` for an unrecorded retrieval date. The seed's December 31 date represents the reporting period's end.

The register describes city and district origins separately. A filled square marks a published value, an outlined square a calculated one and a dotted circle an edit. For example, the district population comes from the provider while the city population is the Observatory's sum. A simple `value` expression inherits its input's origin. Other arithmetic produces a computed figure. An edited input takes precedence in ordinary indicators. Completeness is always the Observatory's calculation.

The store dates a changed number to the edit day and normally clears the previous source text. A quality-only change keeps the figure's date and records `quality_updated` separately. The importer compares period-end figures with the shipped seed to identify changes to exported Amsterdam data. These marks depend on dates and the local register. They do not provide an audit trail. If the register cannot load, the application can run without the marks.

Comparison notes appear next to affected changes. RIVM maps come from separate annual calculation rounds. The transport model applies the same stop and building data to every year. Weesp merged into Amsterdam in March 2022 and district figures include it fully from 2023. The register can restrict a note to selected areas or exclude particular variables for an area with `except`.

### Trends, comparisons and reports

`seriesFor` evaluates one indicator across reporting periods. Unavailable points stay null. `change` compares the first and last computed points. `changeAt` looks back to the previous computed point, which may skip years. Relative change is unavailable when the earlier value is zero. Result cards, dashboard trends and the district card use these series.

`#/compare?p=amsterdam:GA01,amsterdam` compares Centrum-West with the whole city. The comparison accepts up to four places. Each uses its own latest period. A row appears when at least two places can compute that indicator. Completeness is excluded. Check the displayed years before interpreting a difference.

`#/city/amsterdam/report?period=2023` opens an A4 report for the selected period. The report also respects the area query. It covers the summary, results by domain and changes, district extremes where applicable, gaps, methods and sources. Use browser printing to print or save a PDF. Layout and content live in `css/report.css` and `js/views/city/report.js`.

## District rendering and storytelling

**Author credit (2026-12-27).** The home footer keeps the linked author name in both languages. The author meta tag contains the name alone. The home story, city map, presentation and air story show no author overlay or LinkedIn address. Data and basemap attribution stays in place.

`js/views/city/map.js` coordinates the main renderer, overview inset, ranking list and district card. It offers indicators with results for at least 60% of districts in at least one period, excluding completeness. Hover and selection move between the linked views. The SVG district outline provides a loading preview.

- **Simulation** uses `js/ui/engines/twin-engine.js` with three.js 0.186.1. It streams building files by district and draws roads, animated traffic, water, vegetation, sky and lighting. Day, golden hour, night and a continuous cycle change the scene. Moving vehicles, windows, trees and lighting are visual effects. The building extraction uses a fallback height when tile data lacks one.
- **Map** uses `?view=map` on the map route. MapLibre GL JS 6.11.2 draws district geometry over OpenFreeMap tiles with a style from `js/ui/basemap.js`. OpenStreetMap attribution remains visible on the scene in immersive views.
- **Overview** uses Canvas 2D and SVG in `js/ui/inset.js`. Its overhead map shows the camera footprint and lets the reader steer the scene. Distribution (`?inset=dist`) places districts on one value axis, with reference lines and previous-period positions where available.

### Interpreting the visual encoding

Each scene displays one indicator. `js/ui/ramps.js` normally divides computed values into up to five quantile classes, keeping ties together. A legend shows the boundaries. The color ramps distinguish higher-is-better, higher-is-worse, neutral amounts and green space. Annual PM2.5 uses fixed reference breaks at 5, 10, 15 and 25 µg/m³. A district can change quantile color because other districts changed.

Population, population density and household counts can drive height. Other units use thin surfaces in the simulation. The legend's estimate count includes computed districts whose quality is anything other than validated. Population-based results in square metres per person, per 100,000 people or percent receive a small-base warning below 5,000 residents. A high per-person green-space value in a sparsely populated district can reflect its small denominator.

### Renderer internals

The three.js renderers share `geo-core.js`, which projects geographic coordinates onto a local plane at 100 metres per scene unit and shares polygon utilities, easing and parsed layer files. Closing the map releases the layer cache through `clearGeoCache()`. WebGL context loss triggers a reload prompt.

The simulation selects quality tier 0, 1 or 2 from the device. After loading, the renderer can adjust resolution and reduce detail on slow devices. It avoids visible tier changes during the story. To pin a tier for a presentation, set `localStorage.setItem("uo_twin_q", "1")` in the browser console and reload. Use `localStorage.removeItem("uo_twin_q")` and reload to restore automatic selection.

The code also contains a clay district model in `model-engine.js`. It uses land polygons with water cut out, soft shadows, ambient occlusion and HTML labels with collision handling. Its `arrange` method can animate district shapes into a descending ranking, scaling heights against the maximum with a small visible minimum and adding a city reference where comparable. `lenses.js` provides building, park, transit catchment and air haze overlays. The workspace exposes Simulation and Map alongside the inset and list. A `view=rank` query alone does not switch the workspace to the clay renderer.

### One story, two playback modes

`js/views/story.js` chooses the first eligible city with geographic configuration and areas. It excludes the sandbox. Each chapter defines text, a data-driven statistic, links into the workspace, timing and a `stage` function that controls the scene. The home page in `overview.js` follows scroll position. `#/present/amsterdam` in `present.js` advances automatically in a full-screen layout. Use the arrow keys in reading order or Space to advance, P to toggle playback and Escape to exit.

Amsterdam's seven scenes introduce the city, show density, focus on a densely populated district, compare green space, animate yearly population, show PM2.5 at night and close with links to explore. The current chapters use the simulation. The title appears during the opening flight. District boundaries light up, glass surfaces rise and labels follow the selected data. The year appears during playback and air haze follows district values. The final scene returns to neutral boundaries. Camera tours, drift, sky and water shading, depth of field and tier-dependent antialiasing support the transitions. Chapter controls can retain built renderers and cross-fade between them.

## Rebuild from the checked-in inputs

Run the following only when regenerating the data. Serving, testing and packaging the shipped files do not require a rebuild.

```sh
python3 tools/build_app_catalog.py
python3 -m unittest discover -s tests
node --test tests/js/*.test.mjs
```

The builder reads local files with Python's standard library. It rewrites `ui/observatory/data/catalog.json` for inspection and tests, its gzip counterpart `catalog.bin`, `seed_workspace.json`, `sources.json` and `SOURCES.txt`. It writes Amsterdam's boundaries as `cities/amsterdam/areas.geojson` and `land.geojson` under the same data directory and replaces the copied layer tree. The catalog includes a UTC generation timestamp, so rebuilding can change its bytes even with identical inputs. Edit the sources below instead of generated copies.

| Repository input | Purpose |
| --- | --- |
| `indicator_knowledge_base/official_indicators.json` and `official_indicator_variables.json` | Framework entries, names, definitions, methods and base variables. |
| `indicator_knowledge_base/expected_data_owners.json` and `frameworks.json` | Reference records. The builder also defines domain and unit labels in `DOMAIN_LABELS` and `UNIT_LABELS`. |
| `indicator_knowledge_base/completed_formula_extensions.json` | Additional formulas and variable definitions for 231 entries. |
| `indicator_knowledge_base/catalog_arabic_translations.json` | Arabic descriptions and other translated fields keyed by indicator. |
| `data/indicators.json`, `data/variables.json`, `formulas/formula_registry.json` | Operational definitions, their input records and expression trees. |
| `data/values.csv`, `data/values_multi_period.csv`, `data/targets.csv` | Sandbox inputs and targets. The sandbox reads 2026 from `values.csv` and 2025 from `values_multi_period.csv`. |
| `city_workspaces/amsterdam/` | Agency registry under `organizations/`, district values, boundaries and layers under `spatial/`, plus the source register. |

The formula and translation overlays are durable inputs. Their preparation used language models to draft batches with a shared vocabulary, merge and validate expressions, translate descriptions and review selected methods against metadata. Repeating that drafting process would be nondeterministic. The ordinary build requires no model or API key.

To correct a framework expression, check the base record and the matching extension. Keep `formula_expression`, variable definitions and IDs, units, evidence, confidence and notes consistent. Update the translation record and check the generated indicator page. For local formulas, match the indicator's formula ID to the registry and update the local variables as needed. Run the checks above and the browser smoke test after changes. For city creation, the limits of imports and the code needed for another district map, see [the city guide](city.md).

## Refresh Amsterdam from providers

This optional workflow **overwrites source files**. Use a separate working copy when reviewing an update. The fetch scripts depend on external services, fixed Amsterdam identifiers, provider schemas and specific years. A fresh download can differ from the distributed example. For the spatial steps, install NumPy, Shapely 2 or newer, pyproj and mapbox-vector-tile in your Python environment. The optional basemap renderer uses Node 22 or newer and Chrome. Set `CHROME` to the executable. Like the smoke test it requests Metal, and its optional preview uses macOS `sips`.

Use the following dependency order. Review the provider results and registry before running the catalog builder.

1. `tools/fetch_amsterdam_districts.py` retrieves boundaries and BBGA statistics. It writes `gebieden.geojson`, `gebieden_land.geojson` and `district_values.csv`. Land hectares become square kilometres and public green hectares become square metres. **Do not publish this intermediate CSV.** It contains a transport placeholder and partial air data.
2. `tools/fetch_amsterdam_layers.py` caches OpenFreeMap zoom-14 vector tiles under `.cache/tiles_z14/` and produces park, transit, station and district building layers. `tools/fetch_amsterdam_twin.py` uses the tiles for roads, water and green features. To refresh the surrounding ground image, `node tools/bake_twin_basemap.mjs` writes a JPEG and Web Mercator bounds under `spatial/layers/twin/`.
3. `tools/compute_transit_access.py` needs a populated tile cache. An empty cache can produce empty stops and zero access. Verify the tile files from the previous step before running it. The calculation uses cached tiles, land polygons, buildings and district populations. It writes `spatial/layers/stops.json`, `spatial/transit_access.json` and replacement `VAR_POP_PT_ACCESS` rows in the district CSV.
4. `tools/compute_air_quality.py` downloads annual RIVM GCN grids, writes `spatial/air_quality.json` and replaces the `VAR_PM25_ANNUAL` rows.
5. `tools/fetch_amsterdam_traffic_deaths.py` refreshes the separate city-only CSV. This step is optional for the default seed.
6. Record retrieval dates, license references, methods and comparison limits in `city_workspaces/amsterdam/sources.json`. Rebuild and run the checks. The builder checks source coverage, provider fields, license references and bilingual explanations of computed values.

### How the spatial calculations work

**Transport access.** The model assigns a district's BBGA population to buildings by footprint area times height, without distinguishing residential use. It measures straight-line distance from building centroids to stops, using 500 metres for bus or tram and 1,000 metres for metro, rail or ferry. It applies the served share of building volume to each year's population. The same network is reused across years. This differs from SDG 11.2.1 walking-network distance and remains an estimate.

**Air quality.** The model intersects each district's land with a 1 km RD New grid (EPSG:28992). It weights cell concentrations by overlapping land area. `aggregate_city_rows` then weights district means by population, following the population weighting convention of SDG 11.6.2. If the total weight is zero, the builder falls back to an arithmetic mean. Other current district variables are additive. The builder sums the available rows and takes their worst quality, so check district coverage before interpreting an aggregate.

**Road deaths.** The CBS table counts deaths within 30 days of a crash in the municipality, including Weesp before the merger. The fetch script checks five-year sums against a second table and writes city figures only. The current builder sets `SEED_CITY_ONLY_VALUES = False`. Enabling it alone would fail source validation. The CBS input is marked `on_site: false` and the register lacks a `VAR_TRAFFIC_FATALITIES` value entry. Publishing those figures would require a corresponding source-register change and a review of the resulting seed.
