"""Tests for the route revenue estimator."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from revenue_estimator import (
    COST_PER_KM_MID,
    classify_volume,
    estimate_frequency,
    estimate_lane_price,
    pickup_to_dest_km,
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


def test_pickup_to_dest_km_stockholm():
    """Stockholm is ~400 km from Gothenburg (straight) × 1.3 road factor."""
    km = pickup_to_dest_km(59.3293, 18.0686)
    assert 450 < km < 600


def test_pickup_to_dest_km_gothenburg():
    """Candidate at destination should have near-zero haul distance."""
    km = pickup_to_dest_km(57.7089, 11.9746)
    assert km < 1


def test_lane_price_baseline():
    # Stockholm pickup — full corridor haul
    result = estimate_lane_price(
        sni_code="52", facility_area_m2=5000, employee_count=30, volume_score=0.3,
        detour_min=0, lat=59.3293, lon=18.0686,
    )
    assert result["volume_tier"] == "normal"
    assert result["frequency_tier"] == "regular"
    assert result["detour_cost_eur"] == 0
    # Base price should reflect ~516 km haul (Stockholm → Gothenburg)
    assert 900 < result["lane_price_eur"] < 1100


def test_lane_price_scales_with_distance():
    """Closer pickup → lower revenue."""
    stockholm = estimate_lane_price(lat=59.33, lon=18.07)
    norrkoping = estimate_lane_price(lat=58.57, lon=16.15)
    jonkoping = estimate_lane_price(lat=57.78, lon=14.16)
    assert stockholm["lane_price_eur"] > norrkoping["lane_price_eur"] > jonkoping["lane_price_eur"]


def test_lane_price_detour_adds_cost():
    no_detour = estimate_lane_price(detour_min=0, lat=59.33, lon=18.07)
    with_detour = estimate_lane_price(detour_min=15, lat=59.33, lon=18.07)
    assert with_detour["lane_price_eur"] > no_detour["lane_price_eur"]
    assert with_detour["detour_cost_eur"] > 0


def test_high_volume_discount():
    high = estimate_lane_price(sni_code="46", facility_area_m2=5000, lat=59.33, lon=18.07)
    normal = estimate_lane_price(sni_code="52", facility_area_m2=5000, lat=59.33, lon=18.07)
    assert high["lane_price_eur"] < normal["lane_price_eur"]
