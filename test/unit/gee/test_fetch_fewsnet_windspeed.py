import pytest

DATE_RANGE = {"start_date_gee": "2022-06-01", "end_date_gee": "2022-07-31"}


@pytest.fixture
def fewsnet(load_fetcher, monkeypatch):
    module = load_fetcher("fetch_fewsnet_windspeed")
    monkeypatch.setattr(module, "month_agg_sp_mean", lambda *args, **kwargs: [
        {"orgUnit": "O1wNJut8eci", "period": "202206", "mean": 3.71468},
        {"orgUnit": "O1wNJut8eci", "period": "202207", "mean": None},
    ])
    return module


def test_output(fewsnet):
    output = fewsnet.fetch_fewsnet_windspeed(None, DATE_RANGE)

    assert output.to_dict(orient="records") == [{
        "orgUnit": "O1wNJut8eci",
        "period": "202206",
        "dataElement": "pridec_climate_windspeed",
        "value": 3.7147,
    }]


def test_invalid_variable(fewsnet):
    with pytest.raises(ValueError, match="Invalid variable"):
        fewsnet.fetch_fewsnet_windspeed(None, DATE_RANGE, variables=["wrong_variable"])


def test_uses_lagged_date_range(fewsnet, monkeypatch):
    """FEWSNET is published late, so the lagged range must be what is requested."""
    requested = []

    def fake_agg(ic, fc, start, end, params):
        requested.append((start, end))
        return [{"orgUnit": "A", "period": "202206", "mean": 1.0}]

    monkeypatch.setattr(fewsnet, "month_agg_sp_mean", fake_agg)
    monkeypatch.setattr(fewsnet, "enforce_two_month_lag",
                        lambda date_range: {**date_range, "end_date_gee": "2022-06-01"})

    fewsnet.fetch_fewsnet_windspeed(None, DATE_RANGE)

    assert requested == [("2022-06-01", "2022-06-01")]
