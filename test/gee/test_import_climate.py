import importlib
import os

import ee
import pytest
import requests
from importlib.resources import files
import json

from pridec_gee import import_pridec_climate, AVAILABLE_VARIABLES

debug=False
if debug:
    import json
    import os
    from dotenv import load_dotenv
    load_dotenv()
    ee.Authenticate()
    ee.Initialize(project=os.getenv("GEE_PROJECT"))
    #testing on local gee-test instance
    dhis_token = os.getenv("DHIS_TOKEN")
    dhis_url = os.getenv("DHIS_URL")
    parent_ou = os.getenv("PARENT_OU")
    OU_LEVEL = 6 #fokontany
    dryRun = True #default dryRun = True

    geojson_path = "test/data/test_polygons.geojson"
    with open(geojson_path, 'r') as f:
        test_polygons = json.load(f)

    geojson_path = "test/data/rice_subset.geojson"
    with open(geojson_path, 'r') as f:
            test_ricefields = json.load(f)
    import logging

    logger = logging.getLogger(__name__)


@pytest.mark.live
def test_import_pridec_climate(test_ricefields, test_polygons, gee_service_account, gee_key,
                               dhis_url, dhis_token, api_connection, monkeypatch):
    """Dry run from GEE to DHIS2: checks what is sent and how DHIS2 responds. Never writes data."""

    credentials = ee.ServiceAccountCredentials(gee_service_account, gee_key)
    ee.Initialize(credentials)

    rice_fields = ee.FeatureCollection(test_ricefields)
    orgUnit = ee.FeatureCollection(test_polygons)

    date_range = {
        "start_date_gee":"2026-08-01",
        "end_date_gee": "2026-11-30"
    }

    # import_pridec_climate returns None, so wrap post_climate to capture the response.
    # DHIS2 can answer 409 when some values conflict, which post_climate raises as an
    # HTTPError. Keep that response so the conflicts can be checked below.
    import_module = importlib.import_module("pridec_gee.import_pridec_climate")
    real_post_climate = import_module.post_climate
    captured = {}

    def capturing_post_climate(**kwargs):
        captured["kwargs"] = kwargs
        try:
            captured["resp"] = real_post_climate(**kwargs)
        except requests.HTTPError as e:
            if e.response.status_code != 409:
                raise
            captured["resp"] = e.response
        return captured["resp"]

    monkeypatch.setattr(import_module, "post_climate", capturing_post_climate)

    import_pridec_climate(dhis_url=dhis_url, date_range=date_range, orgUnit=orgUnit,
                          rice_features=rice_fields, dhis_token=dhis_token, dryRun=True)

    # what was sent
    assert "resp" in captured, "post_climate was never called"
    assert captured["kwargs"]["dryRun"] is True
    data_values = captured["kwargs"]["payload"]["dataValues"]
    assert {dv["dataElement"] for dv in data_values} == set(AVAILABLE_VARIABLES)

    test_org_units = {
        f["properties"]["orgUnit"]
        for f in test_polygons["features"] + test_ricefields["features"]
    }
    assert {dv["orgUnit"] for dv in data_values} <= test_org_units

    # how DHIS2 responded: the instance may not have every test orgUnit, so conflicts
    # about those are allowed, but any other conflict is a failure
    resp = captured["resp"]
    body = resp.json()
    summary = body.get("response", body)  # DHIS2 >= 2.38 nests the summary
    conflicts = summary.get("conflicts") or []
    other_conflicts = [c for c in conflicts if c.get("object") not in test_org_units]
    assert not other_conflicts, f"Conflicts not caused by a missing orgUnit: {other_conflicts}"
    assert resp.ok or conflicts, f"DHIS2 rejected the import: {resp.text}"

    with pytest.raises(ValueError, match="Invalid variable"):
        import_pridec_climate(dhis_url=dhis_url, date_range=date_range, orgUnit=orgUnit, variables = ["pridec_climate_wrong"],
                          rice_features=rice_fields, dhis_token=dhis_token, dryRun=True)


@pytest.mark.live
@pytest.mark.skipif(os.getenv("PRIDEC_FULL_IMPORT") != "1",
                    reason="Full import writes data to a local DHIS2. Set PRIDEC_FULL_IMPORT=1 to run.")
def test_import_pridec_climate_full_run(local_dhis_url, gee_service_account, gee_key,
                                        dhis_token, api_connection, monkeypatch):
    """Full run (dryRun=False): fetches full data from GEE and posts it to a local DHIS2 instance."""

    credentials = ee.ServiceAccountCredentials(gee_service_account, gee_key)
    ee.Initialize(credentials)

    geojson_path = files("pridec_gee").joinpath("data/pivot_major_rice.geojson")
    with open(geojson_path, 'r') as f:
        rice_json = json.load(f)
    rice_fields = ee.FeatureCollection(rice_json)

    date_range = {
        "start_date_gee":"2026-08-01",
        "end_date_gee": "2026-11-30"
    }

    # import_pridec_climate returns None and only logs failures, so wrap
    # post_climate to capture the real DHIS2 response and the request settings
    import_module = importlib.import_module("pridec_gee.import_pridec_climate")
    real_post_climate = import_module.post_climate
    captured = {}

    def capturing_post_climate(**kwargs):
        captured["kwargs"] = kwargs
        captured["resp"] = real_post_climate(**kwargs)
        return captured["resp"]

    monkeypatch.setattr(import_module, "post_climate", capturing_post_climate)

    import_pridec_climate(dhis_url=local_dhis_url, date_range=date_range, orgUnit=None,
                          parent_ou="VtP4BdCeXIo", ou_level=6,
                          rice_features=rice_fields, dhis_token=dhis_token, dryRun=False)

    assert "resp" in captured, "post_climate was never called"
    assert captured["kwargs"]["dryRun"] is False
    assert len(captured["kwargs"]["payload"]["dataValues"]) > 0

    resp = captured["resp"]
    assert resp.ok, resp.text

    # DHIS2 >= 2.38 nests the import summary under "response"; older versions do not
    body = resp.json()
    summary = body.get("response", body)
    assert summary.get("status") != "ERROR", resp.text
    assert not summary.get("conflicts"), f"Import conflicts: {summary.get('conflicts')}"
    counts = summary.get("importCount", {})
    assert counts.get("imported", 0) + counts.get("updated", 0) + counts.get("ignored", 0) > 0, resp.text




