"""One live test per DHIS2 function. None of them writes data."""
import requests

from pridec_gee import (
    AVAILABLE_VARIABLES,
    delete_historic_climate,
    get_dhis_geojson,
    get_pridec_elements,
    post_climate,
)


def test_get_pridec_elements(dhis_url, dhis_token, api_connection):
    output = get_pridec_elements(dhis_url=dhis_url, dhis_token=dhis_token)
    assert set(AVAILABLE_VARIABLES) <= {element["code"] for element in output}


def test_get_dhis_geojson():
    """Uses the public DHIS2 demo instance, which may be down or retire this version."""
    output = get_dhis_geojson(
        parent_ou="Vth0fbpFcsO",
        ou_level=3,
        dhis_url="https://play.im.dhis2.org/stable-2-40-11/",
        dhis_user="admin",
        dhis_pwd="district",
    )
    assert output["type"] == "FeatureCollection"
    assert len(output["features"]) > 0


def test_post_climate_dry_run(dhis_url, dhis_token, api_connection):
    org_unit = "O1wNJut8eci"
    payload = {"dataValues": [
        {"orgUnit": org_unit, "period": "202001", "dataElement": "pridec_climate_evi", "value": 5e-05},
    ]}
    try:
        post_climate(base_url=dhis_url, payload=payload, token=dhis_token, dryRun=True)
    except requests.HTTPError as e:
        # DHIS2 answers 409 if the instance does not have the test orgUnit. Anything else is a failure.
        if e.response.status_code != 409:
            raise
        body = e.response.json()
        conflicts = body.get("response", body).get("conflicts") or []
        assert conflicts, e.response.text
        assert all(c.get("object") == org_unit for c in conflicts), conflicts


def test_delete_historic_climate_dry_run(dhis_url, dhis_token, api_connection):
    response = delete_historic_climate(
        base_url=dhis_url,
        token=dhis_token,
        orgUnit_ids=["O1wNJut8eci"],
        dataElement="pridec_climate_evi",
        delete_month_range=["202001", "202002"],
        dryRun=True,
    )
    assert response.ok
