import importlib

import pandas as pd
import pytest

from pridec_gee import AVAILABLE_VARIABLES, fetch_climate_gee
from pridec_gee.gee.variables import ERA5_VARIABLES, FEWSNET_VARIABLES, SEN2_VARIABLES

DATE_RANGE = {"start_date_gee": "2025-04-01", "end_date_gee": "2025-04-30"}

# fetcher name -> the variables it returns by default
FETCHERS = {
    "fetch_fewsnet_windspeed": FEWSNET_VARIABLES,
    "fetch_era5_climate": ERA5_VARIABLES,
    "fetch_modis_aod": ["pridec_climate_AOD"],
    "fetch_modis_fire": ["pridec_climate_propFire"],
    "fetch_sen2_indicators": SEN2_VARIABLES,
    "fetch_sen1_flood": ["pridec_climate_floodedRice"],
}


@pytest.fixture
def calls(monkeypatch):
    """Replace every fetcher with a fake, and record how each one is called."""
    module = importlib.import_module("pridec_gee.fetch_climate_gee")
    calls = {}

    def make_fake(name, defaults):
        def fake(features, date_range, variables=defaults, **kwargs):
            calls[name] = {"features": features, "date_range": date_range, **kwargs}
            return pd.DataFrame([
                {"orgUnit": "A", "period": "202504", "dataElement": v, "value": 1.0} for v in variables
            ])
        return fake

    for name, defaults in FETCHERS.items():
        monkeypatch.setattr(module, name, make_fake(name, defaults))
    return calls


def test_all_variables(calls):
    output = fetch_climate_gee(DATE_RANGE, "polygons", rice_features="rice")

    assert set(calls) == set(FETCHERS)
    assert sorted(output["dataElement"]) == sorted(AVAILABLE_VARIABLES)
    assert output.index.tolist() == list(range(len(AVAILABLE_VARIABLES)))
    assert all(call["date_range"] == DATE_RANGE for call in calls.values())
    # flooding uses the rice fields; everything else uses the orgUnits
    assert calls.pop("fetch_sen1_flood")["features"] == "rice"
    assert all(call["features"] == "polygons" for call in calls.values())


@pytest.mark.parametrize("variable", AVAILABLE_VARIABLES)
def test_single_variable_returns_only_that_variable(calls, variable):
    output = fetch_climate_gee(DATE_RANGE, "polygons", variables=[variable], rice_features="rice")

    assert output["dataElement"].tolist() == [variable]
    assert list(calls) == [name for name, variables in FETCHERS.items() if variable in variables]


def test_variables_from_several_sources(calls):
    variables = ["pridec_climate_evi", "pridec_climate_precipitation", "pridec_climate_gao"]
    output = fetch_climate_gee(DATE_RANGE, "polygons", variables=variables)
    assert sorted(output["dataElement"]) == sorted(variables)


def test_invalid_variable(calls):
    with pytest.raises(ValueError, match="Invalid variable"):
        fetch_climate_gee(DATE_RANGE, "polygons", variables=["pridec_climate_wrong"])
    assert calls == {}


def test_flooding_without_rice_features_returns_none(calls, caplog):
    output = fetch_climate_gee(DATE_RANGE, "polygons", variables=["pridec_climate_floodedRice"])
    assert output is None
    assert "rice_features" in caplog.text


@pytest.mark.parametrize("dry_run", [True, False])
def test_dry_run_is_passed_to_flooding(calls, dry_run):
    fetch_climate_gee(DATE_RANGE, "polygons", variables=["pridec_climate_floodedRice"],
                      rice_features="rice", dryRun=dry_run)
    assert calls["fetch_sen1_flood"]["dryRun"] is dry_run
