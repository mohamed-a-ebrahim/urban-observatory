# Use the Observatory for your city

[Run the app](../README.md) to start a city in your browser. You can choose indicators, assign responsibility, enter city-wide values and print a report without changing the code. The form creates one reporting period. Adding periods or districts requires preparing files. Shipping a second city with the app also requires changes to the build.

## From a blank city to a report

1. Open **Cities → New city**. Enter the city name in both English and Arabic. Check **Reporting period**, which defaults to the current year. Country and population are optional. Choose **Create city** to open **Indicator Program**.
2. Choose **Add indicators**. Search for `OBS-POP`, select **Total urban population** (`OBS-POP-001`) and **Population density** (`OBS-POP-002`), then choose **Add selected**. These two indicators share a population input. The program asks for it once, along with **Urban area**. The picker also supports **Tracking only** entries without a formula. The current catalog has none.
3. In **Variables & Agencies**, choose **Add agency**. Supply at least one agency name, choose its type and select **Save**. Coordinator name and email are optional. In the **Variable assignment matrix**, choose an **Assigned agency** for each variable. **Smart auto-assign** can create agencies from catalog owners and fill unassigned rows. Check those matches against local responsibilities. **Request status** tracks progress locally. Assigning a variable sends no message.
4. Open **Data Entry**. Enter **Total urban population** in people and **Urban area** in square kilometres for the same boundary and period. The population from the creation form is a profile field and does **not** fill the calculation input. Use a decimal point, as commas are stripped. Press Enter or leave the field to save and recompute. Set **Value quality** for each figure. A new value starts as **Pending**. Leave unknown values blank rather than treating them as zero.
5. Open **Dashboard → Results**. Both indicators should compute when the inputs are present and the area is positive. Check that density equals population divided by area, rounded to two decimals. **Overview** shows progress, **Agencies & Follow-up** shows outstanding work and **Data Quality** highlights values to check. **Trends** appears only for cities with multiple periods.
6. Open **Report** for the selected period and place. Review the results and data gaps, then choose **Print / save as PDF** and select the PDF destination in the browser's print dialog. A report link points to a view. It carries no locally entered data.

## Back up or move a city

- Select **Export** in the city header or **More actions → Export JSON**. The file `city_<id>.json` contains one city with all its periods, agencies, assignments and values. Review contact fields before sharing. Map files stay on the host. Import only trusted files and review the URLs in `geo`. Opening a mapped city can send requests to the hosts named there.
- In the destination browser, open **Cities → Import city (JSON) → Choose a file** or drop the export into the dialog. Open the imported card's **Dashboard** and compare the period and results. If the ID already exists, the import receives a new ID and the original stays in place. The two names can look identical.
- The browser keeps the workspace in local storage for this site and browser profile. Export before clearing site data, switching hosts or choosing **Reset to demo data**, which discards the entire local workspace. Also export before removing an indicator. Removal deletes assignments and values that no remaining indicator uses across all periods and districts.

## Prepare a district map in a fork

The interface has no district editor, boundary uploader, CSV importer or control to add a period. For a local trial, start with a copy of a city export. Edit the city object, serve its GeoJSON alongside the app and import the edited JSON. To make the city available to all visitors, follow the build steps below.

### Join the records by ID

Use [Amsterdam's seed](../ui/observatory/data/seed_workspace.json) as a reference. Import accepts **one city object** from the `cities` array. The enclosing workspace belongs to the build. Keep the other fields of your export intact.

| Field | What to supply |
| --- | --- |
| `id`, `program` | A unique URL-safe city ID and an array of catalog indicator IDs, such as `ind_obs_pop_002`. Use internal IDs from [catalog.json](../ui/observatory/data/catalog.json) in files. The picker displays codes such as `OBS-POP-002`. |
| `periods` | An array of strings in chronological order. The last is the default. Omit the legacy singular `period` field. |
| `areas` | An array of districts. Each has a unique string `id`, `level` set to `district`, `parent` set to `city`, and `name_en`, `name_ar`, `borough_en`, `borough_ar`. Reserve `city` for city-wide values. |
| `geo` | Set `areas_url` to `data/cities/<id>/areas.geojson`, `center` to a longitude/latitude pair and `zoom` to a number. Optional `focus` positions the simulation. |
| `values[period][area_id][variable_id]` | A record with numeric `value` or `null`, `quality` (`validated`, `estimated`, `pending` or `missing`), `source` text and an `updated` date. Supply a separate `city` entry per period. Editing a district in the browser does not update city totals. |
| `assignments[period][variable_id]` | One record per period and variable, shared across areas. Preserve `agency_id`, `status`, `due` and `note` from the export. Each nonempty agency ID must match an entry in `agencies`. |

Serve the boundaries at `ui/observatory/data/cities/<id>/areas.geojson`. Use a GeoJSON `FeatureCollection` with one `Polygon` or `MultiPolygon` per district in WGS 84 longitude, latitude order. Set **`properties.id`** to the same string used in `areas` and `values`. Include the four name and borough fields in `properties` for the Amsterdam loader.

For example, Amsterdam's Centrum-West has `properties.id` equal to `GA01`. Its 2021 population is stored at `values["2021"]["GA01"]["VAR_POP_TOTAL"]`. The city-wide counterpart uses `"city"` in place of `"GA01"`.

Open **3D Map → Map** to check the boundaries. The [map view](../ui/observatory/js/views/city/map.js) offers a program indicator when it has a formula, is not a completeness measure and computes for **at least 60% of districts in at least one period**. If the list is empty, check input IDs, denominators and coverage. For a district value check, open `#/city/amsterdam/data?period=2021&area=GA01` on the running site and compare with the CSV below. Replace the three identifiers for your own data.

### Include a city in the shared build

[build_app_catalog.py](../tools/build_app_catalog.py) explicitly constructs the demo and Amsterdam. It does not scan workspace directories. Copying a folder or editing the generated seed alone will not reproduce your city on the next build.

1. Prepare inputs under `city_workspaces/<id>/`. The [Amsterdam boundaries](../city_workspaces/amsterdam/spatial/boundaries/gebieden.geojson) use the properties above. The [district CSV](../city_workspaces/amsterdam/spatial/district_values.csv) has one row per period, district and variable. Its header and an existing row are shown below.

   ```csv
   period,area_id,variable_id,value,quality_status,source
   2021,GA01,VAR_POP_TOTAL,43491.0,validated,Gemeente Amsterdam — OIS BBGA BEVTOTAAL 2021
   ```

   Keep keys unique. The loader converts values to floats, so omit missing observations. Check coverage before aggregating. The [agency registry](../city_workspaces/amsterdam/organizations/agency_registry.json) has an `agencies` array with `agency_id`, `name_ar`, `name_en` and optional `agency_type`.
2. Adapt `load_amsterdam_districts()` for your input paths and output directory. Return district metadata and CSV rows, and write the matching `areas.geojson`. The optional `gebieden_land.geojson` becomes `land.geojson` for land-only geometry. Reference it with `geo.land_url` only if provided.
3. Extend `build_seed()` with a city profile, a base period present in the data, program IDs, agencies and a mapping from catalog owners to agency IDs. Replace Amsterdam-specific boundary events, coordinates and source descriptions. Review `aggregate_city_rows()` per variable. It sums everything except annual PM2.5, which uses population weights with an arithmetic mean fallback when the weights sum to zero. Rates and percentages generally need their own aggregation.
4. Build the city-wide records with `seed_city_from_values()`, `period_slice()` and `to_workspace_v2()`. Attach `areas`, populate each district's values and append the city to the returned `cities` list. The Amsterdam branch leaves `city_values.csv` disabled by default.
5. Plan for source attribution. The existing `build_sources()` reads [one registry](../city_workspaces/amsterdam/sources.json). [Source lookup](../ui/observatory/js/core/sources.js) and the [Sources view](../ui/observatory/js/views/sources.js) need changes to support multiple registries. Import discards an embedded source list. A CSV source string alone cannot provide the published/computed labels.
6. Follow the [technical guide](technical.md) to rebuild the catalog and seed, run checks and package the site. Verify the new city in a fresh browser profile. Check a district and the city total against the input for each period. Existing profiles can retain edited cities.

### What the boundaries leave out

Amsterdam's detailed simulation uses additional files under `spatial/layers/`, copied to the city's served `layers/` directory and referenced by `geo.layers`. These include parks, transit, stations, stops, district building files addressed by `buildings/{id}.json`, roads, water, green space and a baked basemap. A boundary file cannot supply that detail.

The scripts in [tools](../tools/) are worked examples. Adapt `fetch_amsterdam_districts.py` for boundaries and observations, `fetch_amsterdam_layers.py` and `fetch_amsterdam_twin.py` for scene data, and `bake_twin_basemap.mjs` for the backdrop. The transit and air calculations in `compute_transit_access.py` and `compute_air_quality.py` also depend on local inputs. `fetch_amsterdam_traffic_deaths.py` supplies city-only figures. Review providers, geographic extent, periods, units, terms and output paths before running any of them for another city. None is a general city downloader.
