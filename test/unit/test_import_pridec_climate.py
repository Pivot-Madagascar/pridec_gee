import importlib
from unittest.mock import MagicMock

import pandas as pd
import pytest

from pridec_gee import import_pridec_climate

DATE_RANGE = {"start_date_gee": "2025-04-01", "end_date_gee": "2025-04-30"}
VARIABLES = ["pridec_climate_evi"]
ROW = {"orgUnit": "O1wNJut8eci", "period": "202504", "dataElement": "pridec_climate_evi", "value": 0.4}


@pytest.fixture
def mocks(monkeypatch):
    """Replace every GEE and DHIS2 call that import_pridec_climate makes."""
    module = importlib.import_module("pridec_gee.import_pridec_climate")
    mocks = MagicMock()
    mocks.fetch_climate_gee.return_value = pd.DataFrame([ROW])
    mocks.get_dhis_geojson.return_value = {"type": "FeatureCollection", "features": []}
    mocks.ee.FeatureCollection.return_value = "downloaded polygons"
    for name in ("fetch_climate_gee", "get_dhis_geojson", "post_climate", "ee"):
        monkeypatch.setattr(module, name, getattr(mocks, name))
    return mocks


def test_fetched_data_is_posted(mocks):
    import_pridec_climate("http://localhost:8080", DATE_RANGE, orgUnit="polygons",
                          variables=VARIABLES, dhis_token="fake-token")

    mocks.fetch_climate_gee.assert_called_once_with(
        date_range=DATE_RANGE, orgUnit="polygons", variables=VARIABLES,
        rice_features=None, dryRun=True,
    )
    mocks.post_climate.assert_called_once_with(
        base_url="http://localhost:8080", payload={"dataValues": [ROW]},
        token="fake-token", user=None, pwd=None, dryRun=True,
    )
    mocks.get_dhis_geojson.assert_not_called()


def test_dry_run_false_is_passed_on(mocks):
    import_pridec_climate("http://localhost:8080", DATE_RANGE, orgUnit="polygons",
                          variables=VARIABLES, dhis_token="fake-token", dryRun=False)

    assert mocks.fetch_climate_gee.call_args.kwargs["dryRun"] is False
    assert mocks.post_climate.call_args.kwargs["dryRun"] is False


def test_orgunits_are_downloaded_when_not_given(mocks):
    import_pridec_climate("http://localhost:8080", DATE_RANGE, parent_ou="VtP4BdCeXIo", ou_level=6,
                          variables=VARIABLES, dhis_user="admin", dhis_pwd="district")

    mocks.get_dhis_geojson.assert_called_once_with(
        parent_ou="VtP4BdCeXIo", ou_level=6, dhis_url="http://localhost:8080",
        dhis_token=None, dhis_user="admin", dhis_pwd="district",
    )
    mocks.ee.FeatureCollection.assert_called_once_with(mocks.get_dhis_geojson.return_value)
    assert mocks.fetch_climate_gee.call_args.kwargs["orgUnit"] == "downloaded polygons"


def test_invalid_variable(mocks):
    with pytest.raises(ValueError, match="Invalid variable"):
        import_pridec_climate("http://localhost:8080", DATE_RANGE, orgUnit="polygons",
                              variables=["pridec_climate_wrong"], dhis_token="fake-token")
    assert mocks.mock_calls == []


def test_flooding_without_rice_features_does_nothing(mocks, caplog):
    import_pridec_climate("http://localhost:8080", DATE_RANGE, orgUnit="polygons",
                          variables=["pridec_climate_floodedRice"], dhis_token="fake-token")
    assert "rice_features" in caplog.text
    assert mocks.mock_calls == []
