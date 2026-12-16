import pytest

DATE_RANGE = {"start_date_gee": "2025-01-01", "end_date_gee": "2025-01-31"}


@pytest.fixture
def era5(load_fetcher, monkeypatch):
    module = load_fetcher("fetch_era5_climate")
    monkeypatch.setattr(module, "month_agg_sp_mean", lambda *args, **kwargs: [
        {
            "orgUnit": "O1wNJut8eci",
            "period": "202501",
            "pridec_climate_temperatureMean_mean": 23.45678,
            "pridec_climate_precipitation_mean": 0.012,
            "pridec_climate_relHumidity_mean": 80.0,
        },
    ])
    return module


def test_all_variables_by_default(era5):
    output = era5.fetch_era5_climate(None, DATE_RANGE)

    assert list(output.columns) == ["orgUnit", "period", "dataElement", "value"]
    assert dict(zip(output["dataElement"], output["value"])) == {
        "pridec_climate_temperatureMean": 23.4568,
        "pridec_climate_precipitation": 12.0,  # metres to millimetres
        "pridec_climate_relHumidity": 80.0,
    }


def test_variable_selection(era5):
    output = era5.fetch_era5_climate(None, DATE_RANGE, variables=["pridec_climate_relHumidity"])

    assert output["dataElement"].tolist() == ["pridec_climate_relHumidity"]
    assert output.index.tolist() == [0]


def test_invalid_variable(era5):
    with pytest.raises(ValueError, match="Invalid variable"):
        era5.fetch_era5_climate(None, DATE_RANGE, variables=["wrong_variable"])


def test_request_sent_to_gee(era5, monkeypatch):
    calls = []

    def fake_agg(ic, fc, start, end, params):
        calls.append((fc, start, end, params))
        return [{
            "orgUnit": "A", "period": "202501",
            "pridec_climate_temperatureMean_mean": 1,
            "pridec_climate_precipitation_mean": 1,
            "pridec_climate_relHumidity_mean": 1,
        }]

    monkeypatch.setattr(era5, "month_agg_sp_mean", fake_agg)
    era5.fetch_era5_climate("polygons", DATE_RANGE)

    era5.ee.ImageCollection.assert_called_once_with("ECMWF/ERA5_LAND/DAILY_AGGR")
    (fc, start, end, params), = calls
    assert (fc, start, end) == ("polygons", "2025-01-01", "2025-01-31")
    assert dict(zip(params["bands"], params["bandsRename"])) == {
        "temp_c": "pridec_climate_temperatureMean",
        "total_precipitation_sum": "pridec_climate_precipitation",
        "RH": "pridec_climate_relHumidity",
    }
