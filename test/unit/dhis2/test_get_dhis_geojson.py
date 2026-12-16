import pytest
import requests

from pridec_gee import get_dhis_geojson

ENDPOINT = "http://localhost:8080/api/organisationUnits.geojson"
POLYGON = {"type": "Polygon", "coordinates": [[[0, 0], [1, 0], [1, 1], [0, 0]]]}
MULTIPOLYGON = {"type": "MultiPolygon", "coordinates": [POLYGON["coordinates"]]}
POINT = {"type": "Point", "coordinates": [0, 0]}


def get(base_url="http://localhost:8080"):
    return get_dhis_geojson(parent_ou="VtP4BdCeXIo", ou_level=6, dhis_url=base_url,
                            dhis_token="fake-token")


@pytest.mark.parametrize("base_url", ["http://localhost:8080", "http://localhost:8080/"])
def test_request(mocked_api, base_url):
    mocked_api.get(ENDPOINT, json={"features": []})

    assert get(base_url) == {"type": "FeatureCollection", "features": []}
    assert mocked_api.calls[0].request.params == {
        "parent": "VtP4BdCeXIo", "level": "6", "fields": "id,geometry",
    }


def test_keeps_only_polygons_and_renames_id(mocked_api):
    mocked_api.get(ENDPOINT, json={"type": "FeatureCollection", "features": [
        {"type": "Feature", "id": "polygon", "geometry": POLYGON, "properties": {"name": "x"}},
        {"type": "Feature", "id": "multi", "geometry": MULTIPOLYGON, "properties": {}},
        {"type": "Feature", "id": "point", "geometry": POINT, "properties": {}},
        {"type": "Feature", "id": "null", "geometry": None, "properties": {}},
        {"type": "Feature", "id": "missing", "properties": {}},
    ]})

    assert get()["features"] == [
        {"type": "Feature", "geometry": POLYGON, "properties": {"orgUnit": "polygon"}},
        {"type": "Feature", "geometry": MULTIPOLYGON, "properties": {"orgUnit": "multi"}},
    ]


@pytest.mark.parametrize("status", [401, 404, 500])
def test_http_error_is_raised(mocked_api, status):
    mocked_api.get(ENDPOINT, status=status)
    with pytest.raises(requests.HTTPError):
        get()
