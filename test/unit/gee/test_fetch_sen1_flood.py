"""Offline tests of how flooding is aggregated from rice fields to orgUnits.

How fields with no value in an image should count is undecided, so it is not tested here.
"""
import pytest

DATE_RANGE = {"start_date_gee": "2025-01-01", "end_date_gee": "2025-02-28"}


def field(org_unit, date, flood, area):
    return {"orgUnit": org_unit, "rice_id": "rice_001", "date": date,
            "floodProp": flood, "rice_area": area}


@pytest.fixture
def run_flood(load_fetcher, monkeypatch):
    """Run fetch_sen1_flood on canned images, returning {(orgUnit, period): value}."""
    sen1 = load_fetcher("fetch_sen1_flood")

    def _run(images):
        monkeypatch.setattr(sen1, "_download_flood_by_image", lambda *args: images)
        output = sen1.fetch_sen1_flood(None, DATE_RANGE)
        assert (output["dataElement"] == "pridec_climate_floodedRice").all()
        return {(r.orgUnit, r.period): r.value for r in output.itertuples()}

    return _run


def test_weighted_by_field_area(run_flood):
    output = run_flood({0: [field("A", "2025-01-05", 1.0, 100), field("A", "2025-01-05", 0.0, 300)]})
    assert output == {("A", "202501"): 0.25}


def test_images_in_a_month_are_averaged(run_flood):
    output = run_flood({
        0: [field("A", "2025-01-05", 0.2, 100)],
        1: [field("A", "2025-01-31", 0.6, 100)],
    })
    assert output == {("A", "202501"): 0.4}


def test_orgunits_and_months_are_kept_separate(run_flood):
    output = run_flood({
        0: [field("A", "2025-01-31", 0.1, 100), field("B", "2025-01-31", 0.2, 50)],
        1: [field("A", "2025-02-01", 0.3, 100), field("B", "2025-02-01", 0.4, 50)],
    })
    assert output == {
        ("A", "202501"): 0.1, ("A", "202502"): 0.3,
        ("B", "202501"): 0.2, ("B", "202502"): 0.4,
    }


def test_out_of_range_proportions_are_dropped(run_flood):
    output = run_flood({0: [
        field("A", "2025-01-05", 1.0, 100),
        field("B", "2025-01-05", 1.2, 100),
        field("C", "2025-01-05", -0.1, 100),
    ]})
    assert output == {("A", "202501"): 1.0}


def test_image_without_records_is_skipped(run_flood):
    output = run_flood({0: [], 1: [field("A", "2025-01-05", 0.5, 100)]})
    assert output == {("A", "202501"): 0.5}


@pytest.mark.parametrize("dry_run", [True, False])
def test_dry_run_is_passed_to_the_download(load_fetcher, monkeypatch, dry_run):
    sen1 = load_fetcher("fetch_sen1_flood")
    received = []

    def fake_download(rice_features, date_range, dryRun):
        received.append((rice_features, date_range, dryRun))
        return {0: [field("A", "2025-01-05", 0.5, 100)]}

    monkeypatch.setattr(sen1, "_download_flood_by_image", fake_download)
    sen1.fetch_sen1_flood("rice", DATE_RANGE, dryRun=dry_run)

    assert received == [("rice", DATE_RANGE, dry_run)]
