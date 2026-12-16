"""Check the calculations that run on GEE against values worked out by hand.

These use small synthetic images, so they do not depend on any upstream dataset.
"""
import math

import ee
import pytest

from pridec_gee.gee.fetch_modis_aod import apply_qa_mask, bitwise_extract
from pridec_gee.gee.utils import (
    add_dewtempC,
    add_evi,
    add_gao,
    add_mndwi,
    add_rh,
    add_tempC,
    mask_s2_clouds,
    month_agg_sp_mean,
    zonal_stats,
)

pytestmark = pytest.mark.usefixtures("gee")


def make_image(date="2025-01-05", **bands):
    """An image with the same value everywhere in each band."""
    return (
        ee.Image.constant(list(bands.values()))
        .rename(list(bands))
        .toFloat()
        .set("system:time_start", ee.Date(date).millis())
    )


def pixel(image):
    """The value of each band at one point. Masked bands are None."""
    return ee.Image(image).reduceRegion(
        reducer=ee.Reducer.first(), geometry=ee.Geometry.Point([0.5, 0.5]), scale=1000
    ).getInfo()


# ---- derived bands ----

def test_add_evi():
    output = pixel(add_evi(make_image(B8=0.4, B4=0.1, B2=0.05)))
    # 2.5 * (0.4 - 0.1) / (0.4 + 6 * 0.1 - 7.5 * 0.05 + 1) = 0.75 / 1.625
    assert output["EVI"] == pytest.approx(0.461538, abs=1e-5)
    assert output["B8"] == pytest.approx(0.4), "original bands are kept"


def test_add_mndwi():
    """McFeeters' index, (green - NIR) / (green + NIR), so SWIR (B11) must not affect it."""
    output = pixel(add_mndwi(make_image(B3=0.1, B8=0.4, B11=0.2)))
    assert output["MNDWI"] == pytest.approx(-0.6, abs=1e-5)


def test_add_gao():
    output = pixel(add_gao(make_image(B8=0.4, B11=0.1)))
    assert output["GAO"] == pytest.approx(0.6, abs=1e-5)


def test_add_temp_c():
    assert pixel(add_tempC(make_image(temperature_2m=298.15)))["temp_c"] == pytest.approx(25, abs=1e-3)


def test_add_dewtemp_c():
    output = pixel(add_dewtempC(make_image(dewpoint_temperature_2m=293.15)))
    assert output["dewtemp_c"] == pytest.approx(20, abs=1e-3)


def test_add_rh_is_100_when_air_is_saturated():
    assert pixel(add_rh(make_image(temp_c=20, dewtemp_c=20)))["RH"] == pytest.approx(100, abs=1e-3)


def test_add_rh_matches_magnus_formula():
    def vapour_pressure(t):
        return math.exp(17.625 * t / (243.04 + t))

    output = pixel(add_rh(make_image(temp_c=25, dewtemp_c=20)))
    assert output["RH"] == pytest.approx(100 * vapour_pressure(20) / vapour_pressure(25), abs=0.01)


# ---- masks ----

@pytest.mark.parametrize("qa, is_clear", [
    (0, True),
    (1 << 10, False),  # cloud
    (1 << 11, False),  # cirrus
    ((1 << 10) | (1 << 11), False),
    ((1 << 9) | (1 << 12), True),  # neighbouring bits are ignored
])
def test_mask_s2_clouds(qa, is_clear):
    image = make_image(B4=5000).addBands(ee.Image.constant(qa).rename("QA60").toUint16())
    output = pixel(mask_s2_clouds(image))["B4"]
    if is_clear:
        assert output == pytest.approx(0.5), "reflectance is divided by 10000"
    else:
        assert output is None


def test_mask_s2_clouds_keeps_the_date():
    image = make_image("2025-01-05", B4=5000).addBands(ee.Image.constant(0).rename("QA60").toUint16())
    # mapped over a collection, as the fetcher does
    masked = ee.ImageCollection([image]).map(mask_s2_clouds).first()
    assert masked.date().format("YYYY-MM-dd").getInfo() == "2025-01-05"


def test_bitwise_extract():
    # bits 8 to 11 of 0b1010_0101_1111_1111 are 0b0101
    assert bitwise_extract(ee.Number(0b1010_0101_1111_1111), 8, 11).getInfo() == 0b0101


@pytest.mark.parametrize("quality, is_kept", [(0, True), (4, True), (5, False), (15, False)])
def test_apply_qa_mask(quality, is_kept):
    # the bits either side of 8 to 11 are set, and must be ignored
    qa = (1 << 12) | (quality << 8) | 0b1111_1111
    image = make_image(Optical_Depth_047=120).addBands(ee.Image.constant(qa).rename("AOD_QA").toUint16())
    assert pixel(apply_qa_mask(image)) == {"Optical_Depth_047": 120 if is_kept else None}


# ---- monthly aggregation ----

@pytest.fixture
def squares(gee):
    """Two 4 degree squares, A and B."""
    def square(west, name):
        return ee.Feature(ee.Geometry.Rectangle([west, 0, west + 4, 4], "EPSG:4326", False), {"orgUnit": name})
    return ee.FeatureCollection([square(0, "A"), square(2, "B")])


@pytest.fixture
def daily_images(gee):
    """Two images in January, one of them in its last hour, and one at the start of February."""
    return ee.ImageCollection([
        make_image("2025-01-05", a=1, b=10),
        make_image("2025-01-31T23:00", a=3, b=30),
        make_image("2025-02-01", a=7, b=70),
    ])


def by_unit_and_month(results, column):
    return {(r["orgUnit"], r["period"]): r[column] for r in results}


def test_month_agg_averages_each_month(daily_images, squares):
    output = month_agg_sp_mean(daily_images, squares, "2025-01-01", "2025-02-28",
                               {"bands": ["a", "b"], "bandsRename": ["x", "y"]})

    # with several bands, columns are <name>_mean
    assert by_unit_and_month(output, "x_mean") == pytest.approx({
        ("A", "202501"): 2, ("B", "202501"): 2, ("A", "202502"): 7, ("B", "202502"): 7,
    })
    assert by_unit_and_month(output, "y_mean") == pytest.approx({
        ("A", "202501"): 20, ("B", "202501"): 20, ("A", "202502"): 70, ("B", "202502"): 70,
    })


def test_month_agg_single_band_column_is_called_mean(daily_images, squares):
    """The single-variable fetchers rename this column, so its name matters."""
    output = month_agg_sp_mean(daily_images, squares, "2025-01-01", "2025-01-31",
                               {"bands": ["a"], "bandsRename": ["x"]})
    assert by_unit_and_month(output, "mean") == pytest.approx({("A", "202501"): 2, ("B", "202501"): 2})


def test_month_agg_end_on_first_day_includes_that_month(daily_images, squares):
    """fetch_sen2_indicators relies on this."""
    output = month_agg_sp_mean(daily_images, squares, "2025-01-01", "2025-02-01",
                               {"bands": ["a"], "bandsRename": ["a"]})
    assert {r["period"] for r in output} == {"202501", "202502"}


def test_month_agg_custom_reducer(daily_images, squares):
    output = month_agg_sp_mean(daily_images, squares, "2025-01-01", "2025-01-31",
                               {"bands": ["a", "b"], "bandsRename": ["a", "b"], "reducer": ee.Reducer.max()})
    assert by_unit_and_month(output, "a_max") == pytest.approx({("A", "202501"): 3, ("B", "202501"): 3})


def test_month_agg_averages_over_space(squares):
    """The image is 1 east of 2 degrees and 0 elsewhere, so it covers half of A and all of B."""
    east = (
        ee.Image.pixelLonLat().select("longitude").gte(2).rename("a")
        .set("system:time_start", ee.Date("2025-01-05").millis())
    )
    output = month_agg_sp_mean(ee.ImageCollection([east]), squares, "2025-01-01", "2025-01-31",
                               {"bands": ["a"], "bandsRename": ["a"]})
    assert by_unit_and_month(output, "mean") == pytest.approx(
        {("A", "202501"): 0.5, ("B", "202501"): 1}, abs=0.01
    )


# ---- zonal_stats ----

def test_zonal_stats_one_row_per_image_and_polygon(daily_images, squares):
    features = zonal_stats(daily_images, squares, {"scale": 100000, "crs": "EPSG:4326"}).getInfo()["features"]
    output = {(f["properties"]["orgUnit"], f["properties"]["datetime"]): f["properties"]["b"] for f in features}
    assert output == pytest.approx({
        (unit, date): value
        for unit in ("A", "B")
        for date, value in [("2025-01-05 00:00:00", 10), ("2025-01-31 23:00:00", 30), ("2025-02-01 00:00:00", 70)]
    })


def test_zonal_stats_renames_properties(daily_images, squares):
    images = daily_images.limit(1).map(lambda image: image.set("sensor", "s1"))
    features = zonal_stats(images, squares, {
        "scale": 100000, "crs": "EPSG:4326",
        "bands": ["a", "b"], "bandsRename": ["x", "y"],
        "imgProps": ["sensor"], "imgPropsRename": ["source"],
        "datetimeName": "month", "datetimeFormat": "YYYYMM",
    }).getInfo()["features"]

    assert features[0]["properties"] == {
        "orgUnit": "A", "x": 1, "y": 10, "source": "s1", "month": "202501", "timestamp": 1736035200000,
    }
