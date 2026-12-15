"""Check that the payload post_climate sends is in a format DHIS2 will accept.

Real data is fetched from GEE (3 months, test polygons and rice subset), but
``requests.post`` is monkeypatched so nothing is sent to a DHIS2 instance.
"""
import json
import math
import re

import ee
import pytest

from pridec_gee import fetch_climate_gee, post_climate, AVAILABLE_VARIABLES

# climate_df fetches from GEE, so every test in this module is live
pytestmark = pytest.mark.live

DATE_RANGE = {
    "start_date_gee": "2025-04-01",
    "end_date_gee": "2025-06-30",
}
EXPECTED_PERIODS = {"202504", "202505", "202506"}

# DHIS2 UIDs: 11 alphanumeric characters, starting with a letter
DHIS2_UID = re.compile(r"^[A-Za-z][A-Za-z0-9]{10}$")
# Monthly period: YYYYMM
MONTHLY_PERIOD = re.compile(r"^\d{4}(0[1-9]|1[0-2])$")
# Plain decimal number: no scientific notation, nan or inf
PLAIN_DECIMAL = re.compile(r"^-?\d+(\.\d+)?$")


class _FakeResponse:
    ok = True
    status_code = 200
    text = '{"status": "OK"}'

    def raise_for_status(self):
        pass


@pytest.fixture(scope="module")
def climate_df(gee_service_account, gee_key):
    """Fetch all PRIDE-C variables from GEE once for every test in this module."""
    credentials = ee.ServiceAccountCredentials(gee_service_account, gee_key)
    ee.Initialize(credentials)

    with open("test/data/test_polygons.geojson") as f:
        org_unit = ee.FeatureCollection(json.load(f))
    with open("test/data/rice_subset.geojson") as f:
        rice_fields = ee.FeatureCollection(json.load(f))

    return fetch_climate_gee(
        date_range=DATE_RANGE,
        orgUnit=org_unit,
        rice_features=rice_fields,
        dryRun=True,
    )


@pytest.fixture
def captured_post(monkeypatch, climate_df):
    """Run post_climate with requests.post replaced, and return what it would have sent."""
    captured = {}

    def fake_post(url, **kwargs):
        captured["url"] = url
        captured.update(kwargs)
        return _FakeResponse()

    monkeypatch.setattr("requests.post", fake_post)

    payload = {"dataValues": climate_df.to_dict(orient="records")}
    resp = post_climate(
        base_url="https://dhis2.example.org/",
        payload=payload,
        token="fake-token",
        dryRun=True,
    )
    assert resp.ok
    captured["input_payload"] = payload
    return captured


def test_post_climate_request_setup(captured_post):
    url = captured_post["url"]
    assert url.startswith("https://dhis2.example.org/api/dataValueSets?")
    assert "dryRun=true" in url
    assert "dataElementIdScheme=code" in url
    assert "orgUnitIdScheme=uid" in url
    assert captured_post["headers"] == {"Authorization": "ApiToken fake-token"}
    assert captured_post["auth"] is None


def test_post_climate_payload_is_valid_json(captured_post):
    # requests serializes json= payloads with allow_nan=False, so NaN/inf would fail here
    body = json.dumps(captured_post["json"], allow_nan=False)
    assert json.loads(body).keys() == {"dataValues"}
    assert len(captured_post["json"]["dataValues"]) > 0


def test_post_climate_data_values_format(captured_post):
    data_values = captured_post["json"]["dataValues"]

    for dv in data_values:
        assert set(dv.keys()) == {"orgUnit", "period", "dataElement", "value"}, dv
        assert DHIS2_UID.match(dv["orgUnit"]), f"Invalid orgUnit UID: {dv}"
        assert isinstance(dv["period"], str) and MONTHLY_PERIOD.match(dv["period"]), f"Invalid period: {dv}"
        assert dv["period"] in EXPECTED_PERIODS, f"Period outside date range: {dv}"
        assert dv["dataElement"] in AVAILABLE_VARIABLES, f"Unknown dataElement: {dv}"
        assert isinstance(dv["value"], str), f"Value should be a string: {dv}"
        assert PLAIN_DECIMAL.match(dv["value"]), f"Value not a plain decimal: {dv}"


def test_post_climate_all_variables_present(captured_post):
    elements = {dv["dataElement"] for dv in captured_post["json"]["dataValues"]}
    assert elements == set(AVAILABLE_VARIABLES)


def test_post_climate_no_duplicate_data_values(captured_post):
    keys = [
        (dv["orgUnit"], dv["period"], dv["dataElement"])
        for dv in captured_post["json"]["dataValues"]
    ]
    assert len(keys) == len(set(keys))


def test_post_climate_values_preserved(captured_post):
    """String conversion must not change the numbers, and the input payload is left numeric."""
    sent = captured_post["json"]["dataValues"]
    original = captured_post["input_payload"]["dataValues"]
    assert len(sent) == len(original)

    for s, o in zip(sent, original):
        assert not isinstance(o["value"], str), "Input payload should not be modified"
        assert math.isclose(float(s["value"]), float(o["value"]), rel_tol=0, abs_tol=1e-12)
