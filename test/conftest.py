"""Fixtures shared by the offline (unit/) and live (live/) tests."""
import json
from pathlib import Path

import pytest

DATA_DIR = Path(__file__).parent / "data"


@pytest.fixture
def test_polygons():
    """Three orgUnit polygons, as a GeoJSON dict."""
    return json.loads((DATA_DIR / "test_polygons.geojson").read_text())


@pytest.fixture
def test_ricefields():
    """124 rice fields, as a GeoJSON dict."""
    return json.loads((DATA_DIR / "rice_subset.geojson").read_text())
