# Urban Observatory

[![DOI: 10.5281/zenodo.25804658](https://zenodo.org/badge/DOI/10.5281/zenodo.25804658.svg)](https://doi.org/10.5281/zenodo.25804658) · [Open the live Observatory](https://obs.autos) · [Source code on GitHub](https://github.com/mohamed-a-ebrahim/urban-observatory) · [City guide](docs/city.md) · [Technical guide](docs/technical.md)

Urban Observatory helps a city turn a list of urban indicators into a data collection plan, a dashboard and a printable report. Choose indicators, see which inputs they share, assign each input to an agency and enter values. The interface supports English and Arabic. Explore Amsterdam as a worked example across 25 districts from 2021 to 2025, or start a city in your own browser.

![Amsterdam in the 3D view with the district map, green and open space per person, rankings and the year selector](docs/amsterdam.png)

*Amsterdam, 2025. The district map and ranking show green and open space per person. The Sources page explains where each figure comes from.*

## Requirements

- **To run locally**, install [Node.js](https://nodejs.org/en/download) 24 and use a current browser with ES modules, import maps, local storage and gzip decompression via `DecompressionStream`. The 3D views need WebGL 2. No npm packages, database, account or API key are required.
- **To test, rebuild or package**, also install [Python](https://www.python.org/downloads/) 3.10 or newer. These operations use its standard library. On Windows, enable the Python launcher. The JavaScript tests use Node's built-in test runner.
- **For the browser test**, use a recent Chrome or Chrome for Testing with working WebGL 2. This guide was checked with Node 24.18.0, Python 3.14.6 and Chrome for Testing 147 on macOS. The [optional Amsterdam data refresh](docs/technical.md#refresh-amsterdam-from-providers) needs additional tools and network access.

## Run locally

On macOS, Linux or Windows, select **Code → Download ZIP** on GitHub, extract it and open a terminal in the folder containing this README. The prepared catalog, datasets, fonts and libraries are included. Run this one command on all three platforms.

```sh
node tools/serve.mjs
```

Open [http://127.0.0.1:8780/](http://127.0.0.1:8780/). Choose **Cities → Amsterdam → Dashboard** to check the example. Keep the terminal open while you work and press **Ctrl+C** to stop. Opening `index.html` directly can block modules and data requests.

## Run the tests

Run each command from the repository root. On Windows use `py -3` in place of `python3` throughout this guide.

```sh
python3 -m unittest discover -s tests
node --test tests/js/*.test.mjs
node tests/smoke.mjs
```

- **Python** checks the shipped catalog, formula references, evidence labels, bilingual fields, seed structure and district IDs.
- **Node** checks calculation and missing-data rules, chart output, routes, migrations, workspace behavior, attribution and license consistency.
- **Browser smoke test** starts its own server and drives headless Chrome through key screens, language changes, source labels, reports, 3D rendering and WebGL context loss. Set the `CHROME` environment variable to the browser executable if needed. Auto-discovery and the Metal graphics flag target macOS. On Linux and Windows, the launcher in [tests/smoke.mjs](tests/smoke.mjs) may need a platform-specific graphics setting.

## Deploy a static site

```sh
python3 tools/package_site.py
node tests/smoke.mjs --dir dist/observatory_site
```

The packager checks required files and replaces `dist/observatory_site/` with a static site. It uses the bundled data. Publish **the contents of that directory** at the root of a static host, with `index.html` at the top level. For example, on Netlify you can deploy the generated directory directly. No Node or Python process runs on the host.

Serve `.js` and `.mjs` as JavaScript. Serve `data/catalog.bin` as raw `application/octet-stream` without marking the stored gzip bytes as HTTP content encoding. The browser decompresses them. Check the home page, `/#/sources` and `/LICENSE.txt` after deployment.

## Use it for your own city

Open **Cities → New city** and enter both names and a reporting period. In **Indicator Program**, try total urban population and population density. They share the population input, so you only need to enter it once alongside urban area in **Data Entry**. Use **Variables & Agencies** to assign responsibility, check **Dashboard → Results**, then print the **Report**. Export the city as JSON to keep a backup or move it to another browser.

[Follow the city walkthrough](docs/city.md) for the exact steps, file formats and a district example. The form creates one period. District boundaries, additional periods and map layers require prepared files. A second built-in city needs code changes. Amsterdam's fetch scripts are specific to its providers.

## Project layout

| Path | Purpose |
| --- | --- |
| [ui/observatory/](ui/observatory/) | Static application, generated data, map engines, fonts and libraries |
| [data/](data/) and [formulas/](formulas/) | Local indicator definitions, variables, expressions and example inputs |
| [indicator_knowledge_base/](indicator_knowledge_base/) | Framework records, calculation extensions and translations |
| [city_workspaces/amsterdam/](city_workspaces/amsterdam/) | Agency registry, sources, observations, boundaries and scene layers |
| [tools/](tools/) and [tests/](tests/) | Local server, catalog builder, source preparation, packager and checks |

The [technical guide](docs/technical.md) explains the data model, formula evaluator, maps, source attribution and build process.

## Fork and contribute

Read the [contribution guide](CONTRIBUTING.md) for issue reporting and pull request review. The [Code of Conduct](CODE_OF_CONDUCT.md) applies to all participants.

1. Sign in to GitHub, select **Fork**, choose your account and select **Create fork**. On your fork, select **Code**, copy the HTTPS URL and use your Git client’s clone command to create a local copy. Create a branch for the change. See [GitHub's fork guide](https://docs.github.com/en/pull-requests/collaborating-with-pull-requests/working-with-forks/fork-a-repo).
2. Edit the source files in the table below. Keep the evidence label and source details with each method. For catalog or seed changes, regenerate the output from the root of your fork.

   ```sh
   python3 tools/build_app_catalog.py
   ```

3. Review the diff, run [all three suites](#run-the-tests), then [package and check the output](#deploy-a-static-site). Check both languages in a fresh browser profile. Commit and publish your branch to your fork, then open a pull request against `main` describing the evidence and checks. Issues and pull requests are welcome. There is no guaranteed response time.

| Change | Start here |
| --- | --- |
| Local indicator or formula | `data/indicators.json`, `data/variables.json` and `formulas/formula_registry.json` |
| Framework indicator or method | `indicator_knowledge_base/official_indicators.json`, `official_indicator_variables.json` and `completed_formula_extensions.json` in the same folder |
| Translation | `ui/observatory/js/core/i18n.js` for controls and `indicator_knowledge_base/catalog_arabic_translations.json` for catalog text |
| Built-in city | [City guide](docs/city.md), the city workspace and `build_seed()` in `tools/build_app_catalog.py` |

## Cite Urban Observatory

To cite Urban Observatory across all versions, use DOI [10.5281/zenodo.25804658](https://doi.org/10.5281/zenodo.25804658). See the [citation metadata](CITATION.cff) for details. For city figures, also cite the data providers listed on the Sources page.

## License and sources

The [MIT license](LICENSE) covers the application code and tools that build its data files, plus the names, definitions and formulas of the Observatory's own `OBS-` indicators. The [published license](https://obs.autos/LICENSE.txt) has the same text.

City data and boundaries, map data and the basemap image, official UN indicator material, fonts and bundled libraries each keep their own terms. See [Sources and license](https://obs.autos/?lang=en#/sources), the [input register](ui/observatory/data/SOURCES.txt) and [third-party notices](ui/observatory/THIRD-PARTY-NOTICES.txt).

## Privacy

The application has no sign-in, analytics or workspace upload. It stores cities, agencies, assignments and values in this browser's local storage (`uo_workspace`), along with separate language and theme preferences. It can read a local simulation quality override. Session storage remembers whether a demo notice appeared.

Agency records can contain an optional coordinator name and email. These fields travel with a city JSON export. Review files before sharing them. Export before clearing site data or resetting the workspace.

The hosting server receives normal file requests. The interactive geographic map also requests map metadata and vector tiles from [OpenFreeMap](https://tiles.openfreemap.org/planet), exposing the requesting IP address and tile locations to that service. The simulation uses bundled layers. Imported cities can point to other map hosts. Only import files you trust.

## Standards and practices

- The catalog draws on the [UN SDG indicator framework and metadata](https://unstats.un.org/sdgs/metadata/) and [UN-Habitat Global Urban Monitoring Framework](https://unhabitat.org/knowledge/publications/the-global-urban-monitoring-framework). Each formula has an evidence label.
- The build reads [CSV](https://www.rfc-editor.org/rfc/rfc4180) observations and [JSON](https://www.rfc-editor.org/rfc/rfc8259) records. Cities import and export as JSON. The browser reads a [gzip](https://www.rfc-editor.org/rfc/rfc1952) catalog and [GeoJSON](https://www.rfc-editor.org/rfc/rfc7946) boundaries.
- The geographic map uses the [MapLibre style specification](https://maplibre.org/maplibre-style-spec/), [vector tiles](https://github.com/mapbox/vector-tile-spec) and the [OpenMapTiles schema](https://openmaptiles.org/schema/).
- Automated tests check the data, calculations and browser behavior. A script generates the deployable site. Libraries and fonts ship locally with their notices.

## Relevance to the Sustainable Development Goals

The Observatory helps examine public transport access and air quality under [Goal 11, targets 11.2 and 11.6](https://sdgs.un.org/goals/goal11). The catalog includes SDG 11.2.1 and 11.6.2. Amsterdam computes related local measures for [transport access](https://obs.autos/?lang=en#/indicator/ind_obs_trn_001) using straight-line distances and [annual PM2.5](https://obs.autos/?lang=en#/indicator/ind_obs_air_001) using Dutch concentration maps, with method differences shown on each indicator page.

## Limits

The catalog contains **263 indicators**. Of their formulas, **189** use official metadata, **12** are proxies, **52** were derived from titles and await review, and **10** are the Observatory's own formulas. A formula can run only when it has the inputs it needs.

Amsterdam is a worked example. Six of its ten program indicators return results, including data completeness. Four lack inputs. The Observatory's figures are not official statistics of the municipality. Read the notes on boundary changes, fixed transport assumptions and annual air maps before comparing years.

---

An independent project · more experiments at [GeoVya Lab](https://lab.geovya.com/?lang=en&theme=dark)

Built by [Mohamed Abdelrahman Ebrahim](https://www.linkedin.com/in/mohamedgis/)
