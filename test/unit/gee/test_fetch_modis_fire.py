DATE_RANGE = {"start_date_gee": "2025-01-01", "end_date_gee": "2025-01-31"}


def test_output(load_fetcher, monkeypatch):
    fire = load_fetcher("fetch_modis_fire")
    requested = []

    def fake_download(org_unit, date_range):
        requested.append((org_unit, date_range))
        return [
            {"orgUnit": "O1wNJut8eci", "period": "202501", "mean": 0.008814},
            {"orgUnit": "RRe6ic0AU1Z", "period": "202501", "mean": 0},
            {"orgUnit": "r4U7PhBKR7S", "period": "202501", "mean": None},
        ]

    monkeypatch.setattr(fire, "_download_fire_monthly", fake_download)

    output = fire.fetch_modis_fire("polygons", DATE_RANGE)

    assert requested == [("polygons", DATE_RANGE)]
    # no fire is a real value and is kept; a missing value is dropped
    assert output.to_dict(orient="records") == [
        {"orgUnit": "O1wNJut8eci", "period": "202501",
         "dataElement": "pridec_climate_propFire", "value": 0.0088},
        {"orgUnit": "RRe6ic0AU1Z", "period": "202501",
         "dataElement": "pridec_climate_propFire", "value": 0.0},
    ]
