# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

`pridec_gee` is a Python (>=3.12) library that extracts monthly environmental and climate variables from Google Earth Engine (GEE) for DHIS2 orgUnit polygons, and can POST them to a DHIS2 instance as `pridec_climate_*` dataElements. It is published to PyPI as `pridec_gee`. The build backend is `uv_build`.

## Commands

```
uv sync                                         # install deps (dev group includes ruff)
uv run ruff check                               # lint (CI runs this with continue-on-error)
uv run coverage run -m pytest -v -s             # full test suite, as CI runs it
uv run pytest test/gee/test_era5_climate.py -vv # one file
uv run pytest test/gee/test_era5_climate.py::test_era5_climate_downloads -vv  # one test
uv build                                        # build sdist/wheel
```

Run tests from the repo root, because fixtures open `test/data/*.geojson` and `.gee-private-key.json` by relative path.

## Testing

### Goal: offline by default

The test suite should run without network access or credentials. Tests should use mocks or monkeypatches for GEE and DHIS2. The **only exception is one live test per public function**, which checks that the function still works against the real service. Write new tests to this standard, and move existing tests toward it when you touch them.

- **DHIS2 (`dhis2/`)**: monkeypatch `requests.get` / `requests.post`. Return a fake response object, and assert on the URL, query parameters, auth headers and payload that would have been sent. `test/dhis2/test_post_climate.py` already captures the payload this way, although it still fetches real GEE data to build it.
- **GEE (`gee/`)**: the network calls are the `.getInfo()` calls in `gee/utils.py` (`month_agg_sp_mean`, `zonal_stats`), in `fetch_modis_fire.py` and in `fetch_sen1_flood.py`.
  - The fetchers also build `ee` objects before calling `.getInfo()`. Without `ee.Initialize()`, building those objects is likely to fail, so patching `.getInfo()` alone won't be enough.
  - Instead, patch the helper in the fetcher's own namespace, e.g. `pridec_gee.gee.fetch_era5_climate.month_agg_sp_mean`, because the helpers are imported by name. Patch the module's `ee` as well, so that the fetcher's own DataFrame logic runs on canned results.
  - The logic these tests cover: column renaming, unit conversions (e.g. precipitation ×1000), `_format_df`, variable selection.
- **Orchestration (`fetch_climate_gee`, `import_pridec_climate`)**: patch the individual `fetch_*` / `post_climate` / `get_dhis_geojson` names in the orchestrating module. `test/gee/test_import_climate.py` already patches `post_climate` this way.
- **Live tests**: use the credential fixtures in `test/conftest.py`, so that they skip when credentials are missing. Limit them to one per function.

### Current state

Most existing tests are still live integration tests against real GEE (and sometimes DHIS2):
- `test/conftest.py` loads `.env` and **skips** a test when its credentials are missing: `GEE_SERVICE_ACCOUNT` plus `.gee-private-key.json` for GEE, and `DHIS_URL`/`DHIS_TOKEN` for DHIS2. A passing run can therefore hide skipped tests, so check the skip count.
- GEE tests authenticate with `ee.ServiceAccountCredentials(gee_service_account, gee_key)` and assert exact values (e.g. `output['value'][2] == 23.8703`). If an upstream dataset is reprocessed, these assertions can fail without any code change.
- `src/pridec_gee/gee/s1_ard/` is excluded from coverage.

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
