"""One live test per fetcher, on the test polygons or rice fields.

A failure on a value with no code change probably means the upstream dataset was reprocessed.
"""
import pytest

from pridec_gee import (
    AVAILABLE_VARIABLES,
    fetch_climate_gee,
    fetch_era5_climate,
    fetch_fewsnet_windspeed,
    fetch_modis_aod,
    fetch_modis_fire,
    fetch_sen1_flood,
    fetch_sen2_indicators,
)

TEST_POLYGONS = {"O1wNJut8eci", "RRe6ic0AU1Z", "r4U7PhBKR7S"}


def value(df, org_unit, period, data_element):
    """The single value for an orgUnit, period and dataElement."""
    match = df[(df["orgUnit"] == org_unit) & (df["period"] == period) & (df["dataElement"] == data_element)]
    assert len(match) == 1, f"Expected one value, found {len(match)}"
    return match["value"].iloc[0]


def approx(expected):
    """Allow 1%, so that tiny upstream changes do not fail the test."""
    return pytest.approx(expected, rel=0.01)


def test_fetch_era5_climate(org_units):
    output = fetch_era5_climate(org_units, {"start_date_gee": "2025-01-01", "end_date_gee": "2025-01-30"})

    assert set(output["orgUnit"]) == TEST_POLYGONS
    assert set(output["period"]) == {"202501"}
    assert value(output, "r4U7PhBKR7S", "202501", "pridec_climate_temperatureMean") == approx(23.8703)
    assert (output.query("dataElement == 'pridec_climate_precipitation'")["value"] >= 0).all()
    assert output.query("dataElement == 'pridec_climate_relHumidity'")["value"].between(0, 100).all()


def test_fetch_fewsnet_windspeed(org_units):
    output = fetch_fewsnet_windspeed(org_units, {"start_date_gee": "2022-06-01", "end_date_gee": "2022-08-30"})

    assert set(output["period"]) == {"202206", "202207", "202208"}
    assert value(output, "RRe6ic0AU1Z", "202206", "pridec_climate_windspeed") == approx(3.7147)


def test_fetch_modis_aod(org_units):
    output = fetch_modis_aod(org_units, {"start_date_gee": "2025-04-01", "end_date_gee": "2025-04-30"})
    assert value(output, "r4U7PhBKR7S", "202504", "pridec_climate_AOD") == approx(84.1799)


def test_fetch_modis_fire(org_units):
    output = fetch_modis_fire(org_units, {"start_date_gee": "2025-01-01", "end_date_gee": "2025-01-30"})

    assert set(output["orgUnit"]) == TEST_POLYGONS
    assert value(output, "O1wNJut8eci", "202501", "pridec_climate_propFire") == approx(0.0088)
    assert value(output, "RRe6ic0AU1Z", "202501", "pridec_climate_propFire") == 0


def test_fetch_sen2_indicators(org_units):
    output = fetch_sen2_indicators(org_units, {"start_date_gee": "2025-06-01", "end_date_gee": "2025-06-30"})

    assert set(output["orgUnit"]) == TEST_POLYGONS
    assert output["value"].between(-1, 1).all()
    assert value(output, "O1wNJut8eci", "202506", "pridec_climate_mndwi") == approx(-0.6555)


def test_fetch_sen1_flood(rice_fields, test_ricefields):
    output = fetch_sen1_flood(rice_fields, {"start_date_gee": "2025-01-01", "end_date_gee": "2025-02-28"},
                              dryRun=True)

    assert set(output["orgUnit"]) <= {f["properties"]["orgUnit"] for f in test_ricefields["features"]}
    assert output["value"].between(0, 1).all()
    assert value(output, "NNFHN9ImezB", "202501", "pridec_climate_floodedRice") == approx(0.485)


def test_fetch_climate_gee(org_units, rice_fields):
    """Every variable together, in a format that DHIS2 accepts."""
    output = fetch_climate_gee(
        orgUnit=org_units,
        date_range={"start_date_gee": "2025-04-01", "end_date_gee": "2025-06-30"},
        rice_features=rice_fields,
        dryRun=True,
    )

    assert set(output["dataElement"]) == set(AVAILABLE_VARIABLES)
    assert value(output, "O1wNJut8eci", "202504", "pridec_climate_temperatureMean") == approx(23.0288)

    assert list(output.columns) == ["orgUnit", "period", "dataElement", "value"]
    assert output["orgUnit"].str.fullmatch(r"[A-Za-z][A-Za-z0-9]{10}").all(), "orgUnits are DHIS2 UIDs"
    assert set(output["period"]) <= {"202504", "202505", "202506"}
    assert output["value"].notna().all()
    assert not output.duplicated(["orgUnit", "period", "dataElement"]).any()
