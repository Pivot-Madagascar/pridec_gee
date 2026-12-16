"""Login handling, which is the same for every function that calls DHIS2."""
import base64

import pytest

from pridec_gee import delete_historic_climate, get_dhis_geojson, get_pridec_elements, post_climate

URL = "http://localhost:8080"


def _get_elements(user=None, pwd=None, token=None):
    return get_pridec_elements(URL, dhis_user=user, dhis_pwd=pwd, dhis_token=token)


def _get_geojson(user=None, pwd=None, token=None):
    return get_dhis_geojson("parent", 6, URL, dhis_user=user, dhis_pwd=pwd, dhis_token=token)


def _post(user=None, pwd=None, token=None):
    return post_climate(URL, {"dataValues": []}, user=user, pwd=pwd, token=token, dryRun=True)


def _delete(user=None, pwd=None, token=None):
    return delete_historic_climate(URL, "pridec_climate_evi", ["202001", "202002"], ["O1wNJut8eci"],
                                   user=user, pwd=pwd, token=token, dryRun=True)


# function, HTTP method, endpoint
CALLS = [
    pytest.param(_get_elements, "GET", "/api/dataElements", id="get_pridec_elements"),
    pytest.param(_get_geojson, "GET", "/api/organisationUnits.geojson", id="get_dhis_geojson"),
    pytest.param(_post, "POST", "/api/dataValueSets", id="post_climate"),
    pytest.param(_delete, "POST", "/api/dataValueSets", id="delete_historic_climate"),
]


@pytest.mark.parametrize("call, method, endpoint", CALLS)
@pytest.mark.parametrize("login", [{}, {"user": "admin"}, {"pwd": "district"}],
                         ids=["nothing", "user only", "password only"])
def test_incomplete_login_is_rejected_before_any_request(mocked_api, call, method, endpoint, login):
    with pytest.raises(ValueError, match="Authentication required"):
        call(**login)
    assert len(mocked_api.calls) == 0


@pytest.mark.parametrize("call, method, endpoint", CALLS)
def test_token(mocked_api, call, method, endpoint):
    mocked_api.add(method, URL + endpoint, json={})
    call(token="fake-token")
    assert mocked_api.calls[0].request.headers["Authorization"] == "ApiToken fake-token"


@pytest.mark.parametrize("call, method, endpoint", CALLS)
def test_user_and_password(mocked_api, call, method, endpoint):
    mocked_api.add(method, URL + endpoint, json={})
    call(user="admin", pwd="district")
    expected = base64.b64encode(b"admin:district").decode()
    assert mocked_api.calls[0].request.headers["Authorization"] == f"Basic {expected}"


@pytest.mark.parametrize("call, method, endpoint", CALLS)
def test_token_is_used_when_both_are_given(mocked_api, call, method, endpoint):
    mocked_api.add(method, URL + endpoint, json={})
    call(user="admin", pwd="district", token="fake-token")
    assert mocked_api.calls[0].request.headers["Authorization"] == "ApiToken fake-token"
