import copy
import json

import numpy as np
import pytest
import requests

from pridec_gee import post_climate
from pridec_gee.dhis2.post_climate import _to_decimal_str

ENDPOINT = "http://localhost:8080/api/dataValueSets"
PAYLOAD = {"dataValues": [
    {"orgUnit": "O1wNJut8eci", "period": "202504", "dataElement": "pridec_climate_propFire", "value": 5e-05},
    {"orgUnit": "O1wNJut8eci", "period": "202504", "dataElement": "pridec_climate_evi", "value": -0.25},
]}


@pytest.mark.parametrize("base_url", ["http://localhost:8080", "http://localhost:8080/"])
@pytest.mark.parametrize("dry_run, expected", [(True, "true"), (False, "false")])
def test_request(mocked_api, base_url, dry_run, expected):
    mocked_api.post(ENDPOINT, json={"status": "OK"})

    response = post_climate(base_url, PAYLOAD, token="fake-token", dryRun=dry_run)

    assert response.json() == {"status": "OK"}
    assert mocked_api.calls[0].request.params == {
        "dryRun": expected,
        "dataElementIdScheme": "code",
        "orgUnitIdScheme": "uid",
        "categoryOptionComboIdScheme": "code",
        "idScheme": "code",
        "importStrategy": "CREATE_AND_UPDATE",
    }


def test_values_are_sent_as_decimal_strings(mocked_api):
    mocked_api.post(ENDPOINT, json={})
    original = copy.deepcopy(PAYLOAD)

    post_climate("http://localhost:8080", PAYLOAD, token="fake-token")

    sent = json.loads(mocked_api.calls[0].request.body)
    assert [dv["value"] for dv in sent["dataValues"]] == ["0.00005", "-0.25"]
    for sent_dv, original_dv in zip(sent["dataValues"], original["dataValues"]):
        assert {**sent_dv, "value": None} == {**original_dv, "value": None}
    assert PAYLOAD == original, "the caller's payload must not be modified"


@pytest.mark.parametrize("status", [401, 409, 500])
def test_http_error_is_raised(mocked_api, status):
    mocked_api.post(ENDPOINT, status=status)
    with pytest.raises(requests.HTTPError):
        post_climate("http://localhost:8080", PAYLOAD, token="fake-token")


@pytest.mark.parametrize("value, expected", [
    (5e-05, "0.00005"),
    (-1e-07, "-0.0000001"),
    (1e20, "100000000000000000000"),
    (12.0, "12"),
    (0, "0"),
    (23.8703, "23.8703"),
    (np.float64(0.1), "0.1"),
    (np.int64(3), "3"),
    ("already text", "already text"),
    (True, True),
    (None, None),
])
def test_to_decimal_str(value, expected):
    assert _to_decimal_str(value) == expected
