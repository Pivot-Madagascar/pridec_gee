import importlib
from unittest.mock import MagicMock

import ee
import pytest

from pridec_gee import fetch_sen2_indicators

debug=False
if debug:
    import json
    import os
    from dotenv import load_dotenv
    load_dotenv()
    ee.Authenticate()
    ee.Initialize(project=os.getenv("GEE_PROJECT"))
    geojson_path = "test/data/test_polygons.geojson"
    with open(geojson_path, 'r') as f:
        test_polygons = json.load(f)

@pytest.mark.live
def test_sen2_inds_downloads(test_polygons, gee_service_account, gee_key):

    credentials = ee.ServiceAccountCredentials(gee_service_account, gee_key)
    ee.Initialize(credentials)

    orgUnit = ee.FeatureCollection(test_polygons)

    date_range = {
        "start_date_gee":"2025-06-01",
        "end_date_gee": "2025-06-30"
    }

    output = fetch_sen2_indicators(orgUnit, date_range)

    assert output['value'][6] == -0.6555


def test_sen2_inds_drops_out_of_range_evi(monkeypatch):
    """EVI outside -1 to 1 is dropped, not kept as NaN, which DHIS2 rejects as non-numeric."""
    # import_module returns the module, not the function of the same name
    sen2 = importlib.import_module("pridec_gee.gee.fetch_sen2_indicators")

    def row(org_unit, evi):
        return {
            "orgUnit": org_unit,
            "period": "202608",
            "pridec_climate_evi_mean": evi,
            "pridec_climate_gao_mean": 0.1,
            "pridec_climate_mndwi_mean": -0.5,
        }

    monkeypatch.setattr(sen2, "ee", MagicMock())
    monkeypatch.setattr(sen2, "month_agg_sp_mean", lambda *args, **kwargs: [
        row("O1wNJut8eci", 0.38),
        row("RRe6ic0AU1Z", 1.7),
        row("r4U7PhBKR7S", -2.4),
    ])

    output = fetch_sen2_indicators(
        orgUnit=None,
        date_range={"start_date_gee": "2026-08-01", "end_date_gee": "2026-08-31"},
    )

    assert output["value"].notna().all()

    # only the in-range EVI value is left
    evi = output[output["dataElement"] == "pridec_climate_evi"]
    assert evi["orgUnit"].tolist() == ["O1wNJut8eci"]
    assert evi["value"].tolist() == [0.38]

    # the other variables for those orgUnits are kept
    assert (output["dataElement"] == "pridec_climate_gao").sum() == 3
    assert (output["dataElement"] == "pridec_climate_mndwi").sum() == 3
