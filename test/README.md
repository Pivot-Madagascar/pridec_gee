# Tests for `pridec_gee`

The tests run with [pytest](https://docs.pytest.org) through [uv](https://docs.astral.sh/uv/). They are split into two folders:

- **`unit/`**: offline tests. They need no network or credentials, and run by default. Any attempt to use the network makes the test fail.
- **`live/`**: tests that call Google Earth Engine (GEE), DHIS2, or both. They run only with `-m live`. Every test in this folder gets the `live` marker automatically.

> [!WARNING]
> One opt-in live test writes data to a DHIS2 instance, and others send it requests. Read [Tests that write to DHIS2](#tests-that-write-to-dhis2) before running the full suite.

## Quick start

```sh
uv sync                                            # install dependencies

uv run pytest                                      # offline tests only (the default)
uv run pytest -m live -rs                          # live tests only, listing the reason for each skip
uv run pytest -m "" -rs                            # everything

# GEE tests only, with no requests to DHIS2
uv run pytest -m live test/live/test_gee_utils.py test/live/test_gee_fetchers.py

uv run pytest test/unit/gee/test_utils.py -vv      # one file
uv run pytest -m live test/live/test_gee_fetchers.py::test_fetch_era5_climate -vv   # one live test

uv run pytest --cov=pridec_gee --cov-report=term-missing   # with coverage
uv run ruff check                                  # lint
```

Live tests need `-m live` even when you name the file, otherwise they are deselected.

## Setup for live tests

1. Create a `.env` file in the repo root:

   ```sh
   # DHIS2: use a local test instance, not production
   DHIS_URL=http://localhost:8080/
   DHIS_TOKEN=<personal access token>

   # Google Earth Engine
   GEE_SERVICE_ACCOUNT=<service account email>
   ```

2. Save the service account's private key as `.gee-private-key.json` in the repo root.

Both files are gitignored. Never commit them. The [main README](../README.md) explains how to get a DHIS2 token and a GEE service account.

`live/conftest.py` loads `.env` automatically. Variables already set in your shell take priority over `.env`, so you can override one for a single run:

```sh
DHIS_URL=http://localhost:8080/ uv run pytest -m live test/live/test_dhis2.py
```

If a credential is missing, the tests that need it are **skipped, not failed**. A green run may therefore have tested very little, so check the skip count.

## Tests that write to DHIS2

Check which `DHIS_URL` is active in `.env` before running live tests.

| Test | When it writes data |
|---|---|
| `test_import_pridec_climate` | Never. It always does a dry run. |
| `test_import_pridec_climate_full_run` | Only when `PRIDEC_FULL_IMPORT=1` **and** `DHIS_URL` is on `localhost`, `127.0.0.1` or `::1`. Otherwise it is skipped. |

The other tests that call DHIS2 only read data or use `dryRun=True`. They still send requests to the instance in `DHIS_URL`.

To do the full import:

```sh
PRIDEC_FULL_IMPORT=1 uv run pytest -m live test/live/test_import_pridec_climate.py::test_import_pridec_climate_full_run -v -s
```

This fetches every variable without the dry-run shortcuts, using the rice fields shipped with the package, so expect it to be slow. The local instance must contain the Pivot orgUnit hierarchy, because the parent orgUnit UID and level are hard-coded in the test. Set the variable on the command line rather than in `.env`, so that the full import never runs by accident.

## What is tested

### Offline (`unit/`)

| File | Covers |
|---|---|
| `gee/test_utils.py` | `validate_variables` and `_format_df` |
| `gee/test_calc_date_range.py` | `calc_date_range` and `enforce_two_month_lag` |
| `gee/test_fetch_*.py` | What each fetcher does with the data GEE returns: column names, unit conversions, variable selection, dropped values |
| `dhis2/test_authentication.py` | Token and password login, for all four DHIS2 functions |
| `dhis2/test_*.py` | Request URL, payload, response handling and HTTP errors for each function |
| `test_fetch_climate_gee.py` | Which fetchers are called, and with what |
| `test_import_pridec_climate.py` | What is fetched and what is posted |
| `test_package.py` | Public names, and that every variable has a dataElement in `docs/` |

### Live (`live/`)

| File | Covers | Services |
|---|---|---|
| `test_gee_utils.py` | The calculations in `gee/utils.py` and the AOD quality mask, on small synthetic images with answers worked out by hand | GEE |
| `test_gee_fetchers.py` | Each `fetch_*` function, on the test polygons or rice fields | GEE |
| `test_dhis2.py` | Each `dhis2/` function. Posts and deletions are dry runs | DHIS2; the public demo server for `get_dhis_geojson` |
| `test_import_pridec_climate.py` | The whole import: a dry run, and an opt-in full import | GEE and DHIS2 |

## Fixtures and test data

| Fixture | Defined in | Provides | Skips the test when |
|---|---|---|---|
| `test_polygons` | `conftest.py` | `data/test_polygons.geojson` as a dict: 3 orgUnit polygons | – |
| `test_ricefields` | `conftest.py` | `data/rice_subset.geojson` as a dict: 124 rice fields | – |
| `mocked_api` | `unit/conftest.py` | Intercepts `requests` calls | – |
| `load_fetcher` | `unit/gee/conftest.py` | Imports a fetcher's module with `ee` mocked | – |
| `gee` | `live/conftest.py` | Logs in to GEE once per session | The service account or key file is missing |
| `org_units`, `rice_fields` | `live/conftest.py` | The test data as `ee.FeatureCollection`s | As for `gee` |
| `dhis_url`, `dhis_token` | `live/conftest.py` | Values from `.env` | The variable is not set |
| `local_dhis_url` | `live/conftest.py` | `DHIS_URL`, for tests that write data | `DHIS_URL` is not set or not on this machine |
| `api_connection` | `live/conftest.py` | Nothing; checks that DHIS2 responds | DHIS2 can't be reached or rejects the token |

The expected values in the live tests depend on the GeoJSON files, so changing the files means updating the assertions. The `.qmd` files beside them are QGIS metadata and are not used by the tests.

## Writing tests

- **Test offline by default.** Mock GEE and DHIS2, and test the package's own logic.
- **Keep one live test per public function**, to check that it still works against the real service.
- **Test GEE calculations live, on synthetic images.** `ee` objects can't be built without credentials, so a mock can't show that a formula is right.
- **Never write to a DHIS2 instance by default.** Use `dryRun=True`. If a test has to write, use the `local_dhis_url` fixture and require an explicit opt-in.

### Mocking DHIS2

The `mocked_api` fixture uses the [responses](https://github.com/getsentry/responses) library. Register the reply, then check what was sent. A request to any other URL raises an error.

```python
from pridec_gee import get_pridec_elements


def test_request(mocked_api):
    mocked_api.get("http://localhost:8080/api/dataElements",
                   json={"dataElements": [{"code": "pridec_climate_AOD"}]})

    output = get_pridec_elements("http://localhost:8080", dhis_token="fake-token")

    assert output == [{"code": "pridec_climate_AOD"}]
    assert mocked_api.calls[0].request.headers["Authorization"] == "ApiToken fake-token"
```

### Mocking GEE

Use `load_fetcher` to mock `ee`, then replace the function that downloads the data **in the fetcher's own module**:

```python
def test_precipitation_is_converted_to_mm(load_fetcher, monkeypatch):
    era5 = load_fetcher("fetch_era5_climate")
    monkeypatch.setattr(era5, "month_agg_sp_mean", lambda *args, **kwargs: [{
        "orgUnit": "O1wNJut8eci",
        "period": "202501",
        "pridec_climate_temperatureMean_mean": 23.5,
        "pridec_climate_precipitation_mean": 0.012,
        "pridec_climate_relHumidity_mean": 80.0,
    }])

    output = era5.fetch_era5_climate(
        None,
        {"start_date_gee": "2025-01-01", "end_date_gee": "2025-01-31"},
        variables=["pridec_climate_precipitation"],
    )

    assert output["value"].tolist() == [12.0]
```

| Fetcher | Function to replace |
|---|---|
| ERA5, FEWSNET, MODIS AOD, Sentinel-2 | `month_agg_sp_mean` |
| MODIS fire | `_download_fire_monthly` |
| Sentinel-1 flooding | `_download_flood_by_image` |

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| Live tests are "deselected" | Add `-m live` |
| `Offline tests must not use the network` | A test in `unit/` is calling a real service. Mock the call |
| `API not reachable` skip | DHIS2 is not running, `DHIS_URL` is wrong, or the token is invalid or expired |
| A GEE test fails on a value, with no code change | The upstream dataset may have been reprocessed. Check the new value is plausible before updating the assertion |
| `test_import_pridec_climate` reports conflicts | Conflicts for test orgUnits missing from the instance are allowed. Any other conflict, such as a missing dataElement, fails the test |
| `test_get_dhis_geojson` fails | The public DHIS2 demo server may be down or may have retired that version. This test has no skip |

## Known gaps

- How `fetch_sen1_flood` should treat rice fields with no value in an image is undecided. They currently count as 0% flooded, and no test covers this.
- `month_agg_sp_mean` raises an error if any month in the range has no images, and returns an empty list if the start date is after the end date. The fetchers do not handle either case, and no test covers them.
- No test checks that `delete_historic_climate` actually deletes data.
- `src/pridec_gee/gee/s1_ard/` is third-party code and is excluded from coverage.
- GitHub Actions are turned off, so nothing runs the tests automatically. Run them locally before opening a pull request or publishing a release.
