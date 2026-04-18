"""Tests for the route revenue estimator."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from revenue_estimator import (
    LANE_BASE_PRICE_EUR,
    classify_volume,
    estimate_frequency,
    estimate_lane_price,
)


def test_classify_volume_high_sni():
    assert classify_volume("4610", 5000) == "high"


def test_classify_volume_high_area():
    assert classify_volume("99", 15000) == "high"


def test_classify_volume_low_sni():
    assert classify_volume("2010", 5000) == "low"


def test_classify_volume_low_area():
    assert classify_volume("99", 500) == "low"


def test_classify_volume_normal():
    assert classify_volume("52", 5000) == "normal"


def test_estimate_frequency_daily():
    assert estimate_frequency(250, 0.9) == "daily"


def test_estimate_frequency_occasional():
    assert estimate_frequency(5, 0.1) == "occasional"


def test_lane_price_baseline():
    result = estimate_lane_price(
        sni_code="52", facility_area_m2=5000, employee_count=30, volume_score=0.3,
        detour_min=0,
    )
    assert result["volume_tier"] == "normal"
    assert result["frequency_tier"] == "regular"
    assert result["lane_price_eur"] == LANE_BASE_PRICE_EUR
    assert result["detour_cost_eur"] == 0


def test_lane_price_detour_adds_cost():
    no_detour = estimate_lane_price(detour_min=0)
    with_detour = estimate_lane_price(detour_min=15)
    assert with_detour["lane_price_eur"] > no_detour["lane_price_eur"]
    assert with_detour["detour_cost_eur"] > 0


def test_high_volume_discount():
    high = estimate_lane_price(sni_code="46", facility_area_m2=5000)
    normal = estimate_lane_price(sni_code="52", facility_area_m2=5000)
    assert high["lane_price_eur"] < normal["lane_price_eur"]
