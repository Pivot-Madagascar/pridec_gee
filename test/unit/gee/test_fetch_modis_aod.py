DATE_RANGE = {"start_date_gee": "2025-04-01", "end_date_gee": "2025-04-30"}


def test_output(load_fetcher, monkeypatch):
    aod = load_fetcher("fetch_modis_aod")
    monkeypatch.setattr(aod, "month_agg_sp_mean", lambda *args, **kwargs: [
        {"orgUnit": "O1wNJut8eci", "period": "202504"},  # cloudy: GEE returns no mean
        {"orgUnit": "r4U7PhBKR7S", "period": "202504", "mean": 84.17991},
    ])

    output = aod.fetch_modis_aod(None, DATE_RANGE)

    assert output.index.tolist() == [0]
    assert output.to_dict(orient="records") == [{
        "orgUnit": "r4U7PhBKR7S",
        "period": "202504",
        "dataElement": "pridec_climate_AOD",
        "value": 84.1799,
    }]
