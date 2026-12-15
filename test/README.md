# Tests for `pridec_gee`

The tests run with [pytest](https://docs.pytest.org) through [uv](https://docs.astral.sh/uv/). They fall into two groups:

- **Offline tests** need no network or credentials.
- **Live tests** are marked `@pytest.mark.live`. They call Google Earth Engine (GEE), DHIS2, or both.

Most tests are currently live. The goal is to have offline tests by default (see [Writing tests](#writing-tests)).

> [!WARNING]
> One opt-in live test writes data to a DHIS2 instance, and others send it requests. Read [Tests that write to DHIS2](#tests-that-write-to-dhis2) before running the full suite.

## Quick start

Run everything from the **repo root**, because the fixtures open files by relative path.

```sh
uv sync                                            # install dependencies

uv run pytest -m "not live"                        # offline tests only
uv run pytest -rs                                  # full suite, listing the reason for each skip
uv run pytest test/gee/test_era5_climate.py -vv    # one file
uv run pytest test/gee/test_era5_climate.py::test_era5_climate_downloads -vv   # one test

# one test, showing its logs and print() output live
uv run pytest test/gee/test_import_climate.py::test_import_pridec_climate -v -s --log-cli-level=INFO

uv run coverage run -m pytest -v -s                # full suite with coverage
uv run coverage report -m                          # show the coverage results
uv run ruff check                                  # lint
```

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

`conftest.py` loads `.env` automatically. Variables already set in your shell take priority over `.env`, so you can override one for a single run:

```sh
DHIS_URL=http://localhost:8080/ uv run pytest test/dhis2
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
PRIDEC_FULL_IMPORT=1 uv run pytest test/gee/test_import_climate.py::test_import_pridec_climate_full_run -v -s
```

This fetches every variable without the dry-run shortcuts, using the rice fields shipped with the package, so expect it to be slow. The local instance must contain the Pivot orgUnit hierarchy, because the parent orgUnit UID and level are hard-coded in the test. Set the variable on the command line rather than in `.env`, so that the full import never runs by accident.

## What is tested

| File | Covers | Services |
|---|---|---|
| **`gee/`** | | |
| `test_calc_date_range.py` | `calc_date_range` | none (offline) |
| `test_era5_climate.py` | `fetch_era5_climate`, including rejection of invalid variable names | GEE |
| `test_fewsnet.py` | `fetch_fewsnet_windspeed` | GEE |
| `test_modis_aod.py` | `fetch_modis_aod` | GEE |
| `test_modis_fire.py` | `fetch_modis_fire` | GEE |
| `test_sen1_flood.py` | `fetch_sen1_flood`, as a dry run | GEE |
| `test_sen2_indicators.py` | `fetch_sen2_indicators`, including dropping out-of-range values | GEE; the out-of-range test is offline |
| `test_fetch_climate_gee.py` | `fetch_climate_gee`, for all variables | GEE |
| `test_import_climate.py` | `import_pridec_climate`, from GEE to DHIS2: a dry run, and an opt-in full import | GEE and DHIS2 |
| **`dhis2/`** | | |
| `test_post_climate.py` | Format of the payload sent by `post_climate` | GEE (the POST to DHIS2 is mocked) |
| `test_get_pridec_elements.py` | `get_pridec_elements` | DHIS2 |
| `test_get_dhis_geojson.py` | `get_dhis_geojson` | Public DHIS2 demo server |
| `test_delete_historic_climate.py` | `delete_historic_climate`: a dry run, and missing-login errors | DHIS2 for the dry run; the error tests are offline |

## Fixtures and test data

Shared fixtures are in `conftest.py`:

| Fixture | Provides | Skips the test when |
|---|---|---|
| `dhis_url`, `dhis_token` | Values from `.env` | The variable is not set |
| `local_dhis_url` | `DHIS_URL`, for tests that write data | `DHIS_URL` is not set or not on this machine |
| `api_connection` | Nothing; checks that DHIS2 responds | DHIS2 can't be reached or rejects the token |
| `gee_service_account`, `gee_project` | Values from `.env` | The variable is not set |
| `gee_key` | Path to `.gee-private-key.json` | The file is missing |
| `test_polygons` | `data/test_polygons.geojson` as a dict: 3 orgUnit polygons | – |
| `test_ricefields` | `data/rice_subset.geojson` as a dict: 124 rice fields | – |

List `dhis_url` before `api_connection` in a test's arguments. `api_connection` raises an error, rather than skipping, if `DHIS_URL` is not set.

The expected values in the tests depend on these GeoJSON files, so changing the files means updating the assertions. The `.qmd` files beside them are QGIS metadata and are not used by the tests.

## Writing tests

- **Test offline by default.** Mock GEE and DHIS2, and test the package's own logic: column names, unit conversions, variable selection, and request URLs and payloads.
- **Keep one live test per public function**, to check that it still works against the real service. Mark it with `@pytest.mark.live` and use the credential fixtures, so that it skips when credentials are missing.
- **Never write to a DHIS2 instance by default.** Use `dryRun=True`. If a test has to write, use the `local_dhis_url` fixture and require an explicit opt-in.
- **Move existing tests towards this standard** when you change them.

### Mocking DHIS2

Replace `requests.get` or `requests.post`, then check what would have been sent:

```python
from pridec_gee import get_pridec_elements


class FakeResponse:
    def raise_for_status(self):
        pass

    def json(self):
        return {"dataElements": [{"code": "pridec_climate_AOD"}]}


def test_get_pridec_elements_request(monkeypatch):
    sent = {}

    def fake_get(url, **kwargs):
        sent.update(url=url, **kwargs)
        return FakeResponse()

    monkeypatch.setattr("requests.get", fake_get)

    output = get_pridec_elements(dhis_url="https://dhis2.example.org/", dhis_token="fake-token")

    assert output == [{"code": "pridec_climate_AOD"}]
    assert sent["url"].startswith("https://dhis2.example.org/api/dataElements?")
    assert sent["headers"] == {"Authorization": "ApiToken fake-token"}
```

### Mocking GEE

Patch two names **in the fetcher's own module**: the helper that downloads the data, and `ee` itself, because building `ee` objects requires a GEE connection.

```python
import importlib
from unittest.mock import MagicMock

from pridec_gee import fetch_era5_climate

# import_module returns the module, not the function of the same name
era5 = importlib.import_module("pridec_gee.gee.fetch_era5_climate")


def test_era5_precipitation_is_converted_to_mm(monkeypatch):
    monkeypatch.setattr(era5, "ee", MagicMock())
    monkeypatch.setattr(era5, "month_agg_sp_mean", lambda *args, **kwargs: [{
        "orgUnit": "O1wNJut8eci",
        "period": "202501",
        "pridec_climate_temperatureMean_mean": 23.5,
        "pridec_climate_precipitation_mean": 0.012,
        "pridec_climate_relHumidity_mean": 80.0,
    }])

    output = fetch_era5_climate(
        orgUnit=None,
        date_range={"start_date_gee": "2025-01-01", "end_date_gee": "2025-01-31"},
        variables=["pridec_climate_precipitation"],
    )

    assert output["value"].tolist() == [12.0]
```

`fetch_modis_fire` and `fetch_sen1_flood` also call `.getInfo()` directly, so they need more mocking than this. For `fetch_climate_gee` and `import_pridec_climate`, patch the functions they call (`fetch_*`, `post_climate`, `get_dhis_geojson`) in the same way.

## Troubleshooting

| Symptom | Likely cause |
|---|---|
| `FileNotFoundError` for `test/data/...`, or GEE tests skip although you have a key | pytest was not run from the repo root |
| `API not reachable` skip | DHIS2 is not running, `DHIS_URL` is wrong, or the token is invalid or expired |
| A GEE test fails on an exact value, with no code change | The upstream dataset may have been reprocessed. Check the new value is plausible before updating the assertion |
| `test_import_pridec_climate` reports conflicts | Conflicts for test orgUnits missing from the instance are allowed. Any other conflict, such as a missing dataElement, fails the test |
| `test_get_dhis_geojson` fails | The public DHIS2 demo server may be down or may have retired that version. This test has no skip |
| `test_get_pridec_elements` fails | The instance must have exactly 11 PRIDE-C climate dataElements, with `pridec_climate_AOD` returned first |

## Known gaps

- Only four tests are offline, and two of them (the `delete_historic_climate` error tests) still skip if `DHIS_URL` is not set.
- No test checks that `delete_historic_climate` actually deletes data.
- `src/pridec_gee/gee/s1_ard/` is third-party code and is excluded from coverage.
- GitHub Actions are turned off, so nothing runs the tests automatically. Run them locally before opening a pull request or publishing a release.
