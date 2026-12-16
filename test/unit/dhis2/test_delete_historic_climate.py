import json

import pytest
import requests

from pridec_gee import delete_historic_climate

ENDPOINT = "http://localhost:8080/api/dataValueSets"


def delete(dry_run=True, months=("202012", "202101"), org_units=("O1wNJut8eci", "RRe6ic0AU1Z")):
    return delete_historic_climate(
        base_url="http://localhost:8080/",
        dataElement="pridec_climate_evi",
        delete_month_range=list(months),
        orgUnit_ids=list(org_units),
        token="fake-token",
        dryRun=dry_run,
    )


@pytest.fixture
def answer(monkeypatch):
    """Answer the confirmation prompt."""
    return lambda text: monkeypatch.setattr("builtins.input", lambda prompt: text)


def test_dry_run_request(mocked_api):
    """pytest makes input() fail, so this also checks that a dry run does not prompt."""
    mocked_api.post(ENDPOINT, json={"status": "OK"})

    assert delete().json() == {"status": "OK"}
    assert mocked_api.calls[0].request.params == {
        "dryRun": "true",
        "dataElementIdScheme": "code",
        "orgUnitIdScheme": "uid",
        "categoryOptionComboIdScheme": "code",
        "idScheme": "code",
        "importStrategy": "DELETE",
        "force": "true",
    }


def test_payload_has_every_month_and_orgunit(mocked_api):
    mocked_api.post(ENDPOINT, json={})
    delete(months=("202012", "202102"))

    data_values = json.loads(mocked_api.calls[0].request.body)["dataValues"]
    assert sorted((dv["period"], dv["orgUnit"]) for dv in data_values) == [
        (period, org_unit)
        for period in ("202012", "202101", "202102")
        for org_unit in ("O1wNJut8eci", "RRe6ic0AU1Z")
    ]
    assert {dv["dataElement"] for dv in data_values} == {"pridec_climate_evi"}


def test_single_month(mocked_api):
    mocked_api.post(ENDPOINT, json={})
    delete(months=("202012", "202012"), org_units=("O1wNJut8eci",))
    assert len(json.loads(mocked_api.calls[0].request.body)["dataValues"]) == 1


def test_confirmed_deletion_is_sent(mocked_api, answer):
    answer("yes")
    mocked_api.post(ENDPOINT, json={})
    delete(dry_run=False)
    assert mocked_api.calls[0].request.params["dryRun"] == "false"


@pytest.mark.parametrize("text", ["no", "", "y", "YES"])
def test_anything_but_yes_sends_nothing(mocked_api, answer, text):
    answer(text)
    assert delete(dry_run=False) is None
    assert len(mocked_api.calls) == 0


@pytest.mark.parametrize("status", [401, 409, 500])
def test_http_error_is_raised(mocked_api, status):
    mocked_api.post(ENDPOINT, status=status)
    with pytest.raises(requests.HTTPError):
        delete()
