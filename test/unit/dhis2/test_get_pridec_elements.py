import pytest
import requests

from pridec_gee import get_pridec_elements

ENDPOINT = "http://localhost:8080/api/dataElements"


@pytest.mark.parametrize("base_url", ["http://localhost:8080", "http://localhost:8080/"])
def test_request_and_output(mocked_api, base_url):
    elements = [{"code": "pridec_climate_AOD", "id": "abc", "displayName": "AOD"}]
    mocked_api.get(ENDPOINT, json={"dataElements": elements})

    assert get_pridec_elements(base_url, dhis_token="fake-token") == elements
    assert mocked_api.calls[0].request.params == {
        "filter": "code:like:pridec_climate",
        "fields": "id,code,displayName,description",
        "paging": "false",
    }


@pytest.mark.parametrize("status", [401, 404, 500])
def test_http_error_is_raised(mocked_api, status):
    mocked_api.get(ENDPOINT, status=status)
    with pytest.raises(requests.HTTPError):
        get_pridec_elements("http://localhost:8080", dhis_token="fake-token")
