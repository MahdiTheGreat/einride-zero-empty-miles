"""Search service: loads candidates, scores them, fetches routes."""

from __future__ import annotations

import csv
import logging
import math
import re
import uuid
from pathlib import Path
from typing import Optional

import requests

from app.schemas import (
    Candidate,
    ChargingNode,
    Coord,
    Detour,
    LanePricing,
    Place,
    Priority,
    RankInputs,
    RankResult,
    Route,
    SearchResponse,
)
from src.rank_metrics import BackhaulRanker, get_sni_weight
from src.revenue_estimator import estimate_lane_price
from src.scrape import (
    GOTHENBURG_LAT,
    GOTHENBURG_LON,
    STOCKHOLM_LAT,
    STOCKHOLM_LON,
    classify_charging_node,
    get_sni_activity,
)

log = logging.getLogger(__name__)

OSRM_BASE = "http://router.project-osrm.org/route/v1/driving"
USER_AGENT = "einride-backhaul-api/1.0"

ROOT = Path(__file__).resolve().parent.parent.parent
CSV_RAW = ROOT / "data" / "candidates_raw.csv"
CSV_SCORING = ROOT / "data" / "backhaul_candidates.csv"

# Well-known city coordinates for the search endpoint
CITY_COORDS: dict[str, tuple[float, float]] = {
    "gothenburg": (57.7089, 11.9746),
    "göteborg": (57.7089, 11.9746),
    "stockholm": (59.3293, 18.0686),
    "jönköping": (57.7826, 14.1618),
    "norrköping": (58.5877, 16.1924),
    "linköping": (58.4108, 15.6214),
    "eskilstuna": (59.3666, 16.5077),
    "malmö": (55.6050, 13.0038),
    "helsingborg": (56.0465, 12.6945),
    "borås": (57.7210, 12.9401),
    "alingsås": (57.9305, 12.5335),
    "södertälje": (59.1955, 17.6253),
    "mjölby": (58.3269, 15.1319),
    "morgongåva": (59.9700, 16.9700),
    "kungälv": (57.8710, 11.9730),
}

_ranker = BackhaulRanker()
_candidate_cache: Optional[list[dict]] = None


def _geocode_city(name: str) -> Optional[tuple[float, float]]:
    """Resolve a city name to (lat, lng). Uses local lookup then Nominatim."""
    key = name.strip().lower()
    if key in CITY_COORDS:
        return CITY_COORDS[key]
    # Fallback: Nominatim
    try:
        resp = requests.get(
            "https://nominatim.openstreetmap.org/search",
            params={"q": name, "format": "json", "limit": 1, "countrycodes": "se"},
            headers={"User-Agent": USER_AGENT},
            timeout=10,
        )
        resp.raise_for_status()
        results = resp.json()
        if results:
            return (float(results[0]["lat"]), float(results[0]["lon"]))
    except Exception:
        log.warning("Nominatim geocoding failed for '%s'", name)
    return None


def _osrm_route(waypoints: list[tuple[float, float]]) -> Optional[dict]:
    """Fetch OSRM route through waypoints [(lon, lat), ...].
    Returns {"coords": [[lat, lng], ...], "duration_s": float, "distance_m": float}.
    """
    coords_str = ";".join(f"{lon},{lat}" for lon, lat in waypoints)
    try:
        resp = requests.get(
            f"{OSRM_BASE}/{coords_str}",
            params={"overview": "full", "geometries": "geojson"},
            headers={"User-Agent": USER_AGENT},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()
        if data.get("code") != "Ok" or not data.get("routes"):
            return None
        route = data["routes"][0]
        geojson_coords = route["geometry"]["coordinates"]
        # GeoJSON [lon, lat] -> Leaflet [lat, lng]
        leaflet_coords = [[c[1], c[0]] for c in geojson_coords]
        return {
            "coords": leaflet_coords,
            "duration_s": route["duration"],
            "distance_m": route["distance"],
        }
    except Exception:
        log.warning("OSRM route fetch failed")
        return None


def _load_candidates_raw() -> list[dict]:
    """Load candidates from candidates_raw.csv."""
    global _candidate_cache
    if _candidate_cache is not None:
        return _candidate_cache

    rows = []
    path = CSV_RAW
    if not path.exists():
        path = CSV_SCORING
    if not path.exists():
        log.warning("No candidate CSV found at %s", path)
        return []

    with path.open(encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)

    _candidate_cache = rows
    log.info("Loaded %d candidates from %s", len(rows), path.name)
    return rows


def _slugify(name: str) -> str:
    """Create a URL-friendly ID from company name."""
    slug = name.lower().strip()
    # Transliterate Swedish characters to ASCII
    for src, dst in [("å", "a"), ("ä", "a"), ("ö", "o"), ("ü", "u")]:
        slug = slug.replace(src, dst)
    slug = re.sub(r"[^a-z0-9]+", "-", slug)
    slug = slug.strip("-")
    return slug or "unknown"


def _compute_fit_score(final_score: float, priority: str) -> int:
    """Convert raw final_score to 0-100 fit_score (same curve as frontend)."""
    if priority == "INCOMPATIBLE":
        return 0
    fit = (
        20
        + 60 * (1 - math.exp(-final_score / 30))
        + 19 * (1 - math.exp(-final_score / 120))
    )
    return max(10, min(99, int(round(fit))))


def _generate_reasons(row: dict, rank_result: dict, charging_node: str) -> list[str]:
    """Generate human-readable reasons from available data."""
    reasons = []
    detour_min = float(row.get("detour_min", 0) or 0)

    if detour_min <= 5:
        reasons.append("Located directly on the corridor route")
    elif detour_min <= 15:
        reasons.append(f"Only {detour_min:.0f} min detour from main route")

    if charging_node in ("yes", "origin", "dest"):
        reasons.append("Near Einride Smartcharger station")
    elif charging_node == "near":
        reasons.append("Close to charging infrastructure")

    area = float(row.get("facility_area_m2", 0) or 0)
    if area >= 50000:
        reasons.append("Large-scale facility with high throughput potential")
    elif area >= 20000:
        reasons.append("Significant facility footprint")

    sni = row.get("sni_code", "")
    if sni.startswith("52"):
        reasons.append("Core logistics/warehousing operation")
    elif sni.startswith("49"):
        reasons.append("Road freight transport operator")
    elif sni.startswith("46"):
        reasons.append("Major wholesale distribution center")
    elif sni.startswith("29"):
        reasons.append("Automotive manufacturing — high outbound volume")

    co2 = rank_result.get("co2_saved_kg", 0)
    if co2 > 200:
        reasons.append(f"High sustainability impact: {co2:.0f} kg CO₂ saved per trip")

    return reasons[:4]


def _sni_to_industry(sni_code: str) -> str:
    """Map SNI code to a short industry label."""
    if not sni_code:
        return "Unknown"
    activity = get_sni_activity(sni_code)
    if activity:
        # Shorten: "Wholesale: household goods (FMCG DCs)" -> "Wholesale"
        return activity.split(":")[0].strip() if ":" in activity else activity
    div = sni_code.split(".")[0]
    mapping = {
        "52": "Warehousing & Logistics",
        "49": "Road Freight",
        "46": "Wholesale Trade",
        "29": "Automotive Manufacturing",
        "28": "Industrial Machinery",
        "10": "Food & Beverage",
        "11": "Beverages",
        "20": "Chemicals",
        "21": "Pharmaceuticals",
    }
    return mapping.get(div, "Industry")


def build_candidate(row: dict) -> Optional[Candidate]:
    """Build a Candidate schema object from a raw CSV row."""
    # Determine column names (candidates_raw.csv vs backhaul_candidates.csv)
    name = row.get("company_name") or row.get("company", "")
    if not name:
        return None

    lat = float(row.get("lat", 0) or 0)
    lon = float(row.get("lon", 0) or 0)
    if not lat or not lon:
        return None

    detour_min = float(row.get("detour_min", 0) or 0)
    area_m2 = float(row.get("facility_area_m2", 0) or 0)
    volume_weight = float(row.get("volume_score") or row.get("volume_weight", 0) or 0)
    compatible = str(row.get("compatible", "true")).lower() == "true"
    sni_code = row.get("sni_code", "")

    # Charging node classification
    charging_node_str = row.get("charging_node", "")
    if not charging_node_str:
        charging_node_str = classify_charging_node(lat, lon)

    # Build lead dict for ranker (matches score_lead expected keys)
    route_match_score = max(0.0, 1 - (detour_min / 30.0))
    closed_deals = int(row.get("closed_deals", 0) or row.get("reliability", 0) or 0)
    sni_weight = float(row.get("sni_weight", 0) or 0) or get_sni_weight(sni_code)

    # Weight estimation: use volume_weight if available, otherwise fall back to
    # area-based estimate (same logic as rank_metrics.load_scraped_leads_from_csv)
    if volume_weight > 0:
        weight_tons = volume_weight * 20
    else:
        area_based_tons = max(4.0, min(24.0, area_m2 / 4000.0))
        weight_tons = area_based_tons * max(0.4, sni_weight)

    # Capacity fit: use volume_weight if available, otherwise estimate from area + SNI
    if volume_weight > 0:
        capacity_fit = min(1.0, max(0.0, volume_weight))
    else:
        area_capacity = min(area_m2 / 120000.0, 1.0) if area_m2 > 0 else 0.3
        capacity_fit = min(1.0, (0.6 * area_capacity) + (0.4 * sni_weight))

    lead = {
        "company": name,
        "area_m2": area_m2,
        "weight_tons": weight_tons,
        "detour_miles": detour_min * 0.62,
        "detour_min": detour_min,
        "capacity_fit": capacity_fit,
        "charging_node": charging_node_str,
        "compatible": compatible,
        "closed_deals": closed_deals,
        "sni_code": sni_code,
        "sni_weight": sni_weight,
    }

    if not compatible:
        rank_result = {
            "company": name,
            "final_score": 0,
            "co2_saved_kg": 0,
            "demand_points": 0,
            "feasibility": 0,
            "priority": "INCOMPATIBLE",
        }
    else:
        rank_result = _ranker.score_lead(lead)
        # score_lead doesn't set priority/final_score (those come from rank_leads normalization)
        # We compute them ourselves for single-candidate scoring
        raw = rank_result.get("raw_score", 0)
        if raw >= 70:
            rank_result["priority"] = "HIGH"
        elif raw >= 40:
            rank_result["priority"] = "MEDIUM"
        else:
            rank_result["priority"] = "LOW"
        rank_result["final_score"] = raw

    priority_str = rank_result["priority"]
    fit_score = _compute_fit_score(rank_result["final_score"], priority_str)

    reasons = _generate_reasons(row, rank_result, charging_node_str)

    # Precompute lane pricing (pickup → Gothenburg distance)
    employee_count = int(row.get("employee_count", 0) or 0)
    pricing = estimate_lane_price(
        sni_code=sni_code,
        facility_area_m2=area_m2,
        employee_count=employee_count,
        volume_score=volume_weight,
        detour_min=detour_min,
        lat=lat,
        lon=lon,
    )

    candidate_id = _slugify(name)

    facility_type = row.get("facility_type", "") or ""
    freight_type = row.get("freight_type", "") or ""
    sni_activity = get_sni_activity(sni_code) or row.get("sni_activity", "") or ""
    source = row.get("source", "") or ""

    return Candidate(
        id=candidate_id,
        name=name,
        industry=_sni_to_industry(sni_code),
        city=row.get("city", "") or None,
        address=row.get("address", "") or None,
        coords=Coord(lat=lat, lng=lon),
        area_m2=area_m2 if area_m2 > 0 else None,
        rank=RankResult(
            final_score=round(rank_result["final_score"], 2),
            feasibility=round(rank_result["feasibility"], 2),
            demand_points=round(rank_result["demand_points"], 2),
            co2_saved_kg=round(rank_result["co2_saved_kg"], 2),
            priority=Priority(priority_str),
        ),
        fit_score=fit_score,
        lane_pricing=LanePricing(**pricing),
        detour=Detour(
            polyline=[],  # populated on-demand for top candidates
            detour_miles=round(detour_min * 0.62, 1),
            detour_min=detour_min,
            route_match_score=round(route_match_score, 4),
        ),
        inputs=RankInputs(
            weight_tons=round(weight_tons, 1),
            capacity_fit=round(capacity_fit, 4),
            charging_node=ChargingNode(charging_node_str) if charging_node_str in ChargingNode.__members__ else ChargingNode.no,
            compatible=compatible,
            signals=[],
        ),
        reasons=reasons,
        contact=None,
        facility_type=facility_type or None,
        freight_type=freight_type or None,
        sni_code=sni_code or None,
        sni_activity=sni_activity or None,
        source=source or None,
    )


def search(origin_name: str, dest_name: str) -> SearchResponse:
    """Run the search pipeline: geocode, load candidates, score, sort."""
    origin_coords = _geocode_city(origin_name)
    dest_coords = _geocode_city(dest_name)

    if not origin_coords:
        origin_coords = (GOTHENBURG_LAT, GOTHENBURG_LON)
    if not dest_coords:
        dest_coords = (STOCKHOLM_LAT, STOCKHOLM_LON)

    origin_lat, origin_lng = origin_coords
    dest_lat, dest_lng = dest_coords

    # Fetch base route polyline from OSRM
    base_route = _osrm_route([(origin_lng, origin_lat), (dest_lng, dest_lat)])
    if base_route:
        polyline = [tuple(p) for p in base_route["coords"]]
        distance_km = round(base_route["distance_m"] / 1000, 1)
        duration_min = int(round(base_route["duration_s"] / 60))
    else:
        polyline = [(origin_lat, origin_lng), (dest_lat, dest_lng)]
        distance_km = 470.0
        duration_min = 330

    route = Route(
        origin=Place(name=origin_name, lat=origin_lat, lng=origin_lng),
        destination=Place(name=dest_name, lat=dest_lat, lng=dest_lng),
        polyline=polyline,
        distance_km=distance_km,
        duration_min=duration_min,
    )

    # Load and score candidates
    rows = _load_candidates_raw()
    candidates: list[Candidate] = []
    for row in rows:
        cand = build_candidate(row)
        if cand is not None:
            candidates.append(cand)

    # Sort: fit_score desc, then final_score desc, then name asc
    candidates.sort(
        key=lambda c: (-c.fit_score, -c.rank.final_score, c.name)
    )

    # Fetch detour polylines for top 5 candidates
    for cand in candidates[:5]:
        detour_route = _osrm_route([
            (origin_lng, origin_lat),
            (cand.coords.lng, cand.coords.lat),
            (dest_lng, dest_lat),
        ])
        if detour_route:
            cand.detour.polyline = [tuple(p) for p in detour_route["coords"]]

    return SearchResponse(
        search_id=str(uuid.uuid4()),
        route=route,
        candidates=candidates,
    )


def get_candidate_by_id(company_id: str) -> Optional[Candidate]:
    """Look up a single candidate by slug ID."""
    rows = _load_candidates_raw()
    for row in rows:
        cand = build_candidate(row)
        if cand is not None and cand.id == company_id:
            return cand
    return None


def get_all_candidates() -> dict[str, Candidate]:
    """Return all candidates keyed by ID."""
    rows = _load_candidates_raw()
    result: dict[str, Candidate] = {}
    for row in rows:
        cand = build_candidate(row)
        if cand is not None:
            result[cand.id] = cand
    return result
