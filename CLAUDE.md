# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

`pridec_gee` is a Python (>=3.12) library that extracts monthly environmental and climate variables from Google Earth Engine (GEE) for DHIS2 orgUnit polygons, and can POST them to a DHIS2 instance as `pridec_climate_*` dataElements. It is published to PyPI as `pridec_gee`. The build backend is `uv_build`.

## Commands

```
uv sync                                         # install deps (dev group: pytest, responses, ruff)
uv run ruff check                               # lint (CI runs this with continue-on-error)
uv run pytest                                   # offline tests only (default)
uv run pytest -m live -rs                       # live tests: real GEE and DHIS2
uv run pytest test/unit/gee/test_utils.py -vv   # one file
uv run pytest -m live test/live/test_gee_fetchers.py::test_fetch_era5_climate -vv  # one live test
uv build                                        # build sdist/wheel
```

## Testing

`test/README.md` has the full guide, including examples. In short:

- **`test/unit/`** is offline and runs by default. An autouse fixture blocks network access.
  - DHIS2: use the `mocked_api` fixture (`responses` library) and assert on the URL, parameters, auth headers and payload.
  - GEE fetchers: use `load_fetcher` to mock `ee`, then patch the download function in the fetcher's own module, because helpers are imported by name: `month_agg_sp_mean`, or `_download_fire_monthly` / `_download_flood_by_image` for fire and flooding.
  - Orchestration: patch the `fetch_*` / `post_climate` / `get_dhis_geojson` names in the orchestrating module.
- **`test/live/`** is marked `live` automatically and needs `-m live`, even when a file is named. Keep one live test per public function.
  - `ee` objects can't be built without `ee.Initialize()`, so the calculations in `gee/utils.py` are tested live on synthetic images (`test_gee_utils.py`).
  - Tests **skip** when credentials are missing (`GEE_SERVICE_ACCOUNT` plus `.gee-private-key.json`; `DHIS_URL`/`DHIS_TOKEN`), so check the skip count.
  - Expected values can change if an upstream dataset is reprocessed, without any code change.
  - DHIS2 tests send requests to the instance in `DHIS_URL`. Check which one is active first.
- `src/pridec_gee/gee/s1_ard/` is third-party, untested and excluded from coverage.

## Architecture

There are two layers plus orchestration, all re-exported from `src/pridec_gee/__init__.py`:

- **`gee/fetch_*.py`**: each takes `(orgUnit: ee.FeatureCollection, date_range, ...)` and returns a long pandas DataFrame with columns `orgUnit`, `period` (YYYYMM string), `dataElement` (a `pridec_climate_*` code) and `value`. Each module defines its own `*_VARIABLES` list. `gee/variables.py` combines these into `AVAILABLE_VARIABLES`, together with the single-variable sources (`AOD`, `propFire`, `floodedRice`).
  - `date_range` is always a dict with the keys `start_date_gee` and `end_date_gee` (YYYY-MM-DD). `gee/calc_date_range.py` builds it.
  - Shared helpers are in `gee/utils.py`: `month_agg_sp_mean` and `zonal_stats` reduce rasters over polygons, the `add_*` functions add derived bands, `validate_variables` checks variable names, and `_format_df` melts wide to long, drops NaNs and rounds to 4 decimal places.
  - `fetch_sen1_flood` works on **rice-field polygons** (`rice_features`), not orgUnits. It is slow (30–45 min) unless `dryRun=True`, which processes only a subset of images. It uses the vendored Sentinel-1 ARD code in `gee/s1_ard/`, which is third-party (adugnag/gee_s1_ard), so avoid restyling it.
- **`dhis2/`**: plain `requests` calls to DHIS2. Auth is either `token` (`Authorization: ApiToken ...`) or `user`/`pwd` basic auth.
  - `post_climate` POSTs to `/api/dataValueSets` using `dataElementIdScheme=code`, `orgUnitIdScheme=uid` and `CREATE_AND_UPDATE`. DHIS2 rejects scientific notation, so values are converted to plain decimal strings at send time (`_to_decimal_str`).
- **Orchestration**:
  - `fetch_climate_gee` picks the fetchers that match `variables` and concatenates their DataFrames.
  - `import_pridec_climate` optionally downloads orgUnit GeoJSON from DHIS2 (`parent_ou`, `ou_level`), calls `fetch_climate_gee`, wraps the result as `{"dataValues": df.to_dict(orient="records")}` and calls `post_climate`.

When adding a variable: add it to the fetcher's `*_VARIABLES` list (or to `gee/variables.py`), wire it into `fetch_climate_gee`, and make sure a matching dataElement code exists in `docs/pridec-climate-metadata.json`.

Note: `dryRun` defaults to `True` in `import_pridec_climate` and `fetch_climate_gee`, but to `False` in `post_climate` and `delete_historic_climate`.

## Config / secrets

`.env` holds `DHIS_URL`, `DHIS_TOKEN` (or `DHIS_USER`/`DHIS_PWD`), `PARENT_OU`, `OU_LEVEL`, `GEE_PROJECT` and `GEE_SERVICE_ACCOUNT`. The GEE key is `.gee-private-key.json` in the repo root. Both are gitignored.

## Release

Releases are done manually; GitHub Actions are turned off (see the 2026-04-23 entry in `labNotebook-pridec-gee.md`), so the workflows in `.github/workflows/` do not currently run. Steps, as listed in the lab notebook:

1. Open a PR into `main` and update `version` in `pyproject.toml`.
2. Commit and push the version bump.
3. Run `git tag vX.X.X`, then `git push origin vX.X.X`.
4. Create the release on GitHub by hand.
5. Run `uv publish` to publish to PyPI.

`labNotebook-pridec-gee.md` is the developer's dated log of design decisions. `scratch/` is ad-hoc exploration and is excluded from ruff. It is not part of the package.
