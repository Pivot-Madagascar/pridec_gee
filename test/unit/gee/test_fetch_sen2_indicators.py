import pytest

AUGUST = {"start_date_gee": "2026-08-01", "end_date_gee": "2026-08-31"}


def row(org_unit="O1wNJut8eci", period="202608", evi=0.38, gao=0.1, mndwi=-0.5):
    return {
        "orgUnit": org_unit,
        "period": period,
        "pridec_climate_evi_mean": evi,
        "pridec_climate_gao_mean": gao,
        "pridec_climate_mndwi_mean": mndwi,
    }


@pytest.fixture
def sen2(load_fetcher, monkeypatch):
    module = load_fetcher("fetch_sen2_indicators")
    monkeypatch.setattr(module, "month_agg_sp_mean", lambda *args, **kwargs: [row()])
    return module


def test_all_variables_by_default(sen2):
    output = sen2.fetch_sen2_indicators(None, AUGUST)

    assert dict(zip(output["dataElement"], output["value"])) == {
        "pridec_climate_evi": 0.38,
        "pridec_climate_gao": 0.1,
        "pridec_climate_mndwi": -0.5,
    }


def test_variable_selection(sen2):
    output = sen2.fetch_sen2_indicators(None, AUGUST, variables=["pridec_climate_gao"])

    assert output["dataElement"].tolist() == ["pridec_climate_gao"]
    assert output.index.tolist() == [0]


def test_invalid_variable(sen2):
    with pytest.raises(ValueError, match="Invalid variable"):
        sen2.fetch_sen2_indicators(None, AUGUST, variables=["wrong_variable"])


def test_out_of_range_values_are_dropped(sen2, monkeypatch):
    """Values outside -1 to 1 are dropped, not kept as NaN, which DHIS2 rejects as non-numeric."""
    monkeypatch.setattr(sen2, "month_agg_sp_mean", lambda *args, **kwargs: [
        row("O1wNJut8eci", evi=0.38),
        row("RRe6ic0AU1Z", evi=1.7),
        row("r4U7PhBKR7S", evi=-2.4),
        row("nqlkol82K9z", evi=1.0),  # the limits themselves are valid
    ])

    output = sen2.fetch_sen2_indicators(None, AUGUST)

    assert output["value"].notna().all()
    evi = output[output["dataElement"] == "pridec_climate_evi"]
    assert dict(zip(evi["orgUnit"], evi["value"])) == {"O1wNJut8eci": 0.38, "nqlkol82K9z": 1.0}
    # the other variables for those orgUnits are kept
    assert (output["dataElement"] == "pridec_climate_gao").sum() == 4
    assert (output["dataElement"] == "pridec_climate_mndwi").sum() == 4


def test_one_request_per_year(sen2, monkeypatch):
    """Requests are split by year to stay under the GEE limit of 5000 features."""
    requested = []

    def fake_agg(ic, fc, start, end, params):
        requested.append((start, end))
        return [row(period=start[:4] + start[5:7])]

    monkeypatch.setattr(sen2, "month_agg_sp_mean", fake_agg)

    output = sen2.fetch_sen2_indicators(
        None, {"start_date_gee": "2023-11-01", "end_date_gee": "2025-02-28"}
    )

    assert requested == [
        ("2023-11-01", "2023-12-01"),
        ("2024-01-01", "2024-12-01"),
        ("2025-01-01", "2025-02-01"),
    ]
    assert set(output["period"]) == {"202311", "202401", "202501"}
