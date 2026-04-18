"""Route revenue estimator for backhaul lane pricing.

Calculates per-shipment lane pricing for each candidate route using:
    Price_shipment = Cost_per_km × Pickup_to_Dest_km × Volume_Factor × Frequency_Factor

Pricing is based on the actual haul distance from the candidate's pickup
location to the destination (Gothenburg), NOT the full corridor length.
"""

import csv
import math
from pathlib import Path

# --- ROUTE CONSTANTS ---
# Gothenburg destination coordinates
DEST_LAT = 57.7089
DEST_LON = 11.9746

# Cost per km range (€/km) — electric truck corridor pricing
COST_PER_KM_LOW = 1.2
COST_PER_KM_HIGH = 2.5
COST_PER_KM_MID = (COST_PER_KM_LOW + COST_PER_KM_HIGH) / 2  # 1.85 €/km


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in km between two WGS84 points."""
    R = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def pickup_to_dest_km(lat: float, lon: float) -> float:
    """Estimate road distance from pickup to Gothenburg.

    Uses haversine × 1.3 detour factor to approximate road distance.
    """
    straight = _haversine_km(lat, lon, DEST_LAT, DEST_LON)
    return straight * 1.3  # road detour factor

# Volume factors by freight category
VOLUME_FACTORS = {
    "high": 0.90,    # FMCG, retail — high volume discount
    "normal": 1.0,
    "low": 1.15,     # Low volume premium
}

# SNI codes that map to high-volume freight
HIGH_VOLUME_SNI = {"46", "10", "47"}  # wholesale, food mfg, retail
# SNI codes that map to low-volume freight
LOW_VOLUME_SNI = {"20", "28"}  # chemicals, industrial machinery

# Frequency factor: more trips/month → better rate
FREQUENCY_FACTORS = {
    "daily": 0.85,       # 20+ trips/month
    "frequent": 0.92,    # 10-19 trips/month
    "regular": 1.0,      # 4-9 trips/month
    "occasional": 1.10,  # 1-3 trips/month
}


def classify_volume(sni_code: str, facility_area_m2: float) -> str:
    """Classify volume tier from SNI code and facility size."""
    sni_2 = str(sni_code)[:2] if sni_code else ""
    if sni_2 in HIGH_VOLUME_SNI or facility_area_m2 > 10000:
        return "high"
    if sni_2 in LOW_VOLUME_SNI or facility_area_m2 < 1000:
        return "low"
    return "normal"


def estimate_frequency(employee_count: int, volume_score: float) -> str:
    """Estimate shipment frequency from employee count and volume score."""
    if employee_count > 200 or volume_score > 0.8:
        return "daily"
    if employee_count > 50 or volume_score > 0.5:
        return "frequent"
    if employee_count > 10 or volume_score > 0.2:
        return "regular"
    return "occasional"


def estimate_lane_price(
    sni_code: str = "",
    facility_area_m2: float = 0,
    employee_count: int = 0,
    volume_score: float = 0,
    detour_min: float = 0,
    lat: float = 0,
    lon: float = 0,
) -> dict:
    """Calculate lane price for a single candidate.

    Revenue is based on the haul distance from the candidate's pickup
    location to Gothenburg (destination), not the full corridor.

    Returns dict with pricing breakdown for frontend consumption.
    """
    volume_tier = classify_volume(sni_code, facility_area_m2)
    frequency_tier = estimate_frequency(employee_count, volume_score)

    volume_factor = VOLUME_FACTORS[volume_tier]
    frequency_factor = FREQUENCY_FACTORS[frequency_tier]

    # Compute haul distance: pickup → Gothenburg
    if lat and lon:
        haul_km = pickup_to_dest_km(lat, lon)
    else:
        # Fallback: full corridor
        haul_km = 470.0

    base_price = COST_PER_KM_MID * haul_km

    # Detour adds cost: extra km at mid-rate (1 min ≈ 1 km)
    detour_cost = detour_min * COST_PER_KM_MID

    lane_price = (base_price * volume_factor * frequency_factor) + detour_cost

    return {
        "lane_price_eur": round(lane_price, 2),
        "base_price_eur": round(base_price, 2),
        "volume_tier": volume_tier,
        "volume_factor": volume_factor,
        "frequency_tier": frequency_tier,
        "frequency_factor": frequency_factor,
        "detour_cost_eur": round(detour_cost, 2),
        "cost_per_km_eur": COST_PER_KM_MID,
    }


def estimate_all_from_csv(csv_path: Path) -> list[dict]:
    """Load candidates_raw.csv and compute lane prices for all candidates."""
    results = []
    with csv_path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            pricing = estimate_lane_price(
                sni_code=row.get("sni_code", ""),
                facility_area_m2=float(row.get("facility_area_m2", 0) or 0),
                employee_count=int(row.get("employee_count", 0) or 0),
                volume_score=float(row.get("volume_score", 0) or 0),
                detour_min=float(row.get("detour_min", 0) or 0),
                lat=float(row.get("lat", 0) or 0),
                lon=float(row.get("lon", 0) or 0),
            )
            results.append({
                "company_name": row.get("company_name", "Unknown"),
                "city": row.get("city", ""),
                **pricing,
            })
    return results


if __name__ == "__main__":
    csv_file = Path(__file__).resolve().parent.parent / "data" / "candidates_raw.csv"
    estimates = estimate_all_from_csv(csv_file)
    estimates.sort(key=lambda x: x["lane_price_eur"])

    print(f"{'Company':<30} | {'City':<15} | {'Lane Price':>10} | {'Vol':>6} | {'Freq':<10} | {'Detour €':>8}")
    print("-" * 95)
    for e in estimates:
        print(
            f"{e['company_name']:<30} | {e['city']:<15} | "
            f"€{e['lane_price_eur']:>8.2f} | {e['volume_tier']:>6} | "
            f"{e['frequency_tier']:<10} | €{e['detour_cost_eur']:>6.2f}"
        )
