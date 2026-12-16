import json
from pathlib import Path

import pridec_gee
from pridec_gee import AVAILABLE_VARIABLES

METADATA = Path(__file__).parents[2] / "docs" / "pridec-climate-metadata.json"


def test_star_import_exposes_public_names():
    namespace = {}
    exec("from pridec_gee import *", namespace)
    assert set(pridec_gee.__all__) <= set(namespace)
    assert namespace["AVAILABLE_VARIABLES"] == AVAILABLE_VARIABLES


def test_every_variable_has_a_dhis2_data_element():
    metadata = json.loads(METADATA.read_text())
    codes = {element.get("code") for element in metadata["dataElements"]}
    assert set(AVAILABLE_VARIABLES) <= codes


def test_variables_are_unique():
    assert len(AVAILABLE_VARIABLES) == len(set(AVAILABLE_VARIABLES))
