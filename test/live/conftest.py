"""Fixtures for live tests. Every test in this folder is marked `live` automatically."""
import os
from pathlib import Path
from urllib.parse import urlparse

import ee
import pytest
import requests
from dotenv import load_dotenv

ROOT = Path(__file__).parents[2]
LIVE_DIR = Path(__file__).parent

load_dotenv(ROOT / ".env")


def pytest_collection_modifyitems(items):
    for item in items:
        if LIVE_DIR in item.path.parents:
            item.add_marker(pytest.mark.live)


@pytest.fixture(scope="session")
def gee():
    """Log in to GEE once per session, or skip if credentials are missing."""
    account = os.getenv("GEE_SERVICE_ACCOUNT")
    key = ROOT / ".gee-private-key.json"
    if not account:
        pytest.skip("No GEE Service Account available")
    if not key.is_file():
        pytest.skip("No GEE Private Key available")
    ee.Initialize(ee.ServiceAccountCredentials(account, str(key)))


@pytest.fixture
def org_units(gee, test_polygons):
    return ee.FeatureCollection(test_polygons)


@pytest.fixture
def rice_fields(gee, test_ricefields):
    return ee.FeatureCollection(test_ricefields)


@pytest.fixture(scope="session")
def dhis_token():
    token = os.getenv("DHIS_TOKEN")
    if not token:
        pytest.skip("No DHIS2 API token available")
    return token


@pytest.fixture(scope="session")
def dhis_url():
    url = os.getenv("DHIS_URL")
    if not url:
        pytest.skip("No DHIS2 URL available")
    return url


@pytest.fixture(scope="session")
def local_dhis_url(dhis_url):
    """DHIS_URL, but only if it is on this machine. Use for tests that write data."""
    if urlparse(dhis_url).hostname not in {"localhost", "127.0.0.1", "::1"}:
        pytest.skip("DHIS_URL is not a local instance, refusing to write data to it")
    return dhis_url


@pytest.fixture(scope="session")
def api_connection(dhis_url, dhis_token):
    """Skip if DHIS2 does not respond or rejects the token."""
    try:
        r = requests.get(
            f"{dhis_url.rstrip('/')}/api/system/info",
            headers={"Authorization": f"ApiToken {dhis_token}"},
            timeout=5,
        )
        r.raise_for_status()
    except requests.RequestException as e:
        pytest.skip(f"API not reachable: {e}")
