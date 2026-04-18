#!/usr/bin/env python3
"""Backhaul candidate scraper for Einride Gothenburg-Stockholm corridor.

Scrapes industrial/warehouse facilities along the E20 corridor from OSM,
enriches with Swedish company data from ABPI.se, computes route detours
via OSRM, and outputs a scored candidate CSV.

Usage:
    uv run python scrape.py              # Full pipeline
    uv run python scrape.py --dry-run    # Seed list + OSRM only (no Overpass/ABPI)
"""

import argparse
import csv
import json
import logging
import math
import os
import re
import time
from pathlib import Path

from concurrent.futures import ThreadPoolExecutor, as_completed

import requests
from tqdm import tqdm

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
log = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

GOTHENBURG_LON, GOTHENBURG_LAT = 11.970, 57.706
STOCKHOLM_LON, STOCKHOLM_LAT = 18.065, 59.333

OVERPASS_URL = "https://overpass-api.de/api/interpreter"
ABPI_BASE = "https://abpi.se/api"
NOMINATIM_URL = "https://nominatim.openstreetmap.org"
OSRM_BASE = "http://router.project-osrm.org/route/v1/driving"

BBOX = "56.0,12.5,59.5,18.5"  # south,west,north,east — excludes Denmark

USER_AGENT = "einride-backhaul-scraper/0.1 (hackathon project)"

# Load ABPI_TOKEN from .env file if present
_env_path = Path(__file__).resolve().parent.parent / ".env"
if _env_path.exists():
    for _line in _env_path.read_text().splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _k, _, _v = _line.partition("=")
            os.environ.setdefault(_k.strip(), _v.strip())

ABPI_API_KEY: str = os.environ.get("ABPI_TOKEN", "")
ABPI_EMAIL: str = os.environ.get("ABPI_EMAIL", "")
ABPI_CLIENT_NAME: str = os.environ.get("ABPI_CLIENT_NAME", "")

CACHE_DIR = Path(__file__).resolve().parent.parent / ".cache"

_abpi_bearer_token: str = ""

CSV_COLUMNS = [
    "company_name",
    "org_number",
    "address",
    "city",
    "postcode",
    "lat",
    "lon",
    "sni_code",
    "sni_activity",
    "sni_weight",
    "facility_type",
    "facility_area_m2",
    "detour_min",
    "freight_type",
    "compatible",
    "revenue_sek",
    "turnover_band",
    "employee_count",
    "number_of_vehicles",
    "volume_score",
    "source",
]

SEED_COMPANIES = [
    # --- Confirmed Einride partners / customers ---
    {"company_name": "DB Schenker terminal", "city": "Jönköping", "lat": 57.74, "lon": 14.20, "sni_code": "52.10", "facility_type": "3pl", "freight_type": "dry_van"},
    {"company_name": "Catena Ingelsta", "city": "Norrköping", "lat": 58.57, "lon": 16.15, "sni_code": "52.10", "facility_type": "3pl", "freight_type": "dry_van"},
    {"company_name": "Apotea DC", "city": "Morgongåva", "lat": 59.97, "lon": 16.97, "sni_code": "46.46", "facility_type": "warehouse", "freight_type": "dry_van"},
    {"company_name": "Volvo Cars Torslanda", "city": "Gothenburg", "lat": 57.72, "lon": 11.97, "sni_code": "29.10", "facility_type": "manufacture", "freight_type": "dry_van"},
    # --- Automotive corridor ---
    {"company_name": "Scania Södertälje", "city": "Södertälje", "lat": 59.19, "lon": 17.63, "sni_code": "29.10", "facility_type": "manufacture", "freight_type": "dry_van"},
    {"company_name": "Volvo Trucks Gothenburg", "city": "Gothenburg", "lat": 57.715, "lon": 11.945, "sni_code": "29.10", "facility_type": "manufacture", "freight_type": "dry_van"},
    {"company_name": "Volvo Penta", "city": "Gothenburg", "lat": 57.707, "lon": 11.938, "sni_code": "29.10", "facility_type": "manufacture", "freight_type": "dry_van"},
    {"company_name": "SKF Gothenburg", "city": "Gothenburg", "lat": 57.727, "lon": 12.008, "sni_code": "28.15", "facility_type": "manufacture", "freight_type": "dry_van"},
    # --- Major wholesale DCs along E20 ---
    {"company_name": "IKEA DC Eskilstuna", "city": "Eskilstuna", "lat": 59.36, "lon": 16.48, "sni_code": "46.49", "facility_type": "warehouse", "freight_type": "dry_van"},
    {"company_name": "Elgiganten DC", "city": "Jönköping", "lat": 57.78, "lon": 14.16, "sni_code": "46.43", "facility_type": "warehouse", "freight_type": "dry_van"},
    {"company_name": "PostNord Jönköping terminal", "city": "Jönköping", "lat": 57.75, "lon": 14.18, "sni_code": "52.10", "facility_type": "3pl", "freight_type": "dry_van"},
    {"company_name": "DHL Jönköping", "city": "Jönköping", "lat": 57.76, "lon": 14.21, "sni_code": "52.10", "facility_type": "3pl", "freight_type": "dry_van"},
    {"company_name": "DSV Jönköping", "city": "Jönköping", "lat": 57.73, "lon": 14.22, "sni_code": "52.10", "facility_type": "3pl", "freight_type": "dry_van"},
    {"company_name": "Axfood DC Jönköping", "city": "Jönköping", "lat": 57.77, "lon": 14.13, "sni_code": "46.39", "facility_type": "warehouse", "freight_type": "food"},
    {"company_name": "ICA Kungälv DC", "city": "Kungälv", "lat": 57.87, "lon": 11.97, "sni_code": "46.39", "facility_type": "warehouse", "freight_type": "food"},
    # --- Norrköping / Linköping cluster ---
    {"company_name": "PostNord Norrköping terminal", "city": "Norrköping", "lat": 58.59, "lon": 16.17, "sni_code": "52.10", "facility_type": "3pl", "freight_type": "dry_van"},
    {"company_name": "Toyota Material Handling", "city": "Mjölby", "lat": 58.33, "lon": 15.13, "sni_code": "28.22", "facility_type": "manufacture", "freight_type": "dry_van"},
    {"company_name": "Saab Linköping", "city": "Linköping", "lat": 58.41, "lon": 15.68, "sni_code": "30.30", "facility_type": "manufacture", "freight_type": "dry_van"},
    # --- Stockholm area ---
    {"company_name": "PostNord Stockholm terminal", "city": "Stockholm", "lat": 59.37, "lon": 17.97, "sni_code": "52.10", "facility_type": "3pl", "freight_type": "dry_van"},
    {"company_name": "DHL Stockholm Västberga", "city": "Stockholm", "lat": 59.30, "lon": 18.00, "sni_code": "52.10", "facility_type": "3pl", "freight_type": "dry_van"},
    {"company_name": "Bring Stockholm", "city": "Stockholm", "lat": 59.35, "lon": 17.95, "sni_code": "52.10", "facility_type": "3pl", "freight_type": "dry_van"},
    {"company_name": "AstraZeneca Södertälje", "city": "Södertälje", "lat": 59.18, "lon": 17.64, "sni_code": "21.20", "facility_type": "manufacture", "freight_type": "pharma"},
    # --- Gothenburg port / logistics zone ---
    {"company_name": "Gothenburg Port logistics", "city": "Gothenburg", "lat": 57.706, "lon": 11.970, "sni_code": "52.24", "facility_type": "3pl", "freight_type": "dry_van"},
    {"company_name": "Maersk Gothenburg terminal", "city": "Gothenburg", "lat": 57.70, "lon": 11.93, "sni_code": "52.24", "facility_type": "3pl", "freight_type": "dry_van"},
    {"company_name": "Stena Line freight terminal", "city": "Gothenburg", "lat": 57.71, "lon": 11.94, "sni_code": "52.29", "facility_type": "3pl", "freight_type": "dry_van"},
    # --- Alingsås area ---
    {"company_name": "DHL Alingsås", "city": "Alingsås", "lat": 57.93, "lon": 12.53, "sni_code": "52.10", "facility_type": "3pl", "freight_type": "dry_van"},
]

GENERIC_NAMES = frozenset(
    {"warehouse", "building", "industri", "industrial", "lager", "byggnad", ""}
)

TEST_COMPANIES = [
    "DB Schenker",
    "Catena",
    "Apotea",
    "Volvo Cars",
    "Scania",
    "IKEA",
    "Elgiganten",
    "PostNord",
    "DHL",
    "H&M",
]

_AREA_PATTERNS = re.compile(
    r"(industriomr|verksamhetsomr|industriby|industrigallerian|"
    r"industri\s+omr|industriområde|verksamhetsområde|"
    r"f\.?d\.?\s|bruk$|sågen$|verket$|hamn$|depå$|"
    r"havn$|erhvervsomr|vattenverk)",
    flags=re.IGNORECASE,
)


def looks_like_company(name: str) -> bool:
    """True if name looks like an actual company rather than an OSM area label."""
    if not name or len(name) < 4:
        return False
    if name.lower() in GENERIC_NAMES:
        return False
    if _AREA_PATTERNS.search(name):
        return False
    if re.match(r"^[\d\s\-]+$", name):
        return False
    return True


def matches_test_company(name: str) -> bool:
    """True if name contains any TEST_COMPANIES entry (case-insensitive)."""
    name_lower = name.lower()
    return any(tc.lower() in name_lower for tc in TEST_COMPANIES)


# ---------------------------------------------------------------------------
# SNI code mapping
# ---------------------------------------------------------------------------

# Divisions worth keeping in the pipeline. Rows with an SNI outside this set
# (and with a known SNI) are dropped. Unknown SNI rows are kept — the scorer
# will handle them conservatively.
TARGET_DIVISIONS = frozenset({
    "46", "49", "52",  # core logistics / wholesale
    "29", "28",        # manufacturing (automotive, machinery)
    "10", "11",        # food & beverage (keep, mark incompatible)
    "20", "21",        # chemicals & pharma (keep, mark incompatible)
})

# Drop-on-sight: retail storefronts misclassified as warehouses in OSM.
RETAIL_DIVISIONS = frozenset({"47", "45", "55", "56", "68", "77"})

# Manual prior weights per 2-digit SNI division.  Used downstream by the
# scorer but attached here so the CSV is self-contained for analysis.
SNI_WEIGHTS: dict[str, float] = {
    "52": 1.00,  # warehousing — pure logistics
    "49": 1.00,  # road freight operators
    "29": 0.90,  # automotive manufacturing
    "46": 0.85,  # wholesale DCs
    "28": 0.75,  # machinery manufacturing
    "11": 0.65,  # beverage mfg (partly ambient)
    "10": 0.60,  # food mfg (mostly cold chain)
    "21": 0.40,  # pharma (incompatible but keep for visibility)
    "20": 0.30,  # chemicals (mostly incompatible)
}

# 4-digit level activity descriptions — used for logging / debugging only.
SNI_ACTIVITIES: dict[str, str] = {
    # 46 — Wholesale trade
    "46.1": "Wholesale: agricultural raw materials",
    "46.2": "Wholesale: food, beverages, tobacco",
    "46.3": "Wholesale: household goods (FMCG DCs)",
    "46.4": "Wholesale: consumer electronics, textiles",
    "46.5": "Wholesale: machinery and equipment",
    "46.6": "Wholesale: mining, construction materials",
    "46.7": "Wholesale: other specialised",
    "46.9": "Wholesale: non-specialised (general merchandise DCs)",
    # 49 — Land transport
    "49.41": "Road freight transport",
    "49.42": "Removal services",
    # 52 — Warehousing & support
    "52.10": "Warehousing and storage",
    "52.21": "Service activities for land transport",
    "52.24": "Cargo handling",
    "52.29": "Other transport support (forwarders, brokers)",
    # 29 — Motor vehicles
    "29.10": "Manufacture of motor vehicles",
    "29.20": "Bodies, trailers, semi-trailers",
    "29.31": "Electrical/electronic equipment for vehicles",
    "29.32": "Other vehicle parts and accessories",
    # 28 — Machinery
    "28.15": "Bearings, gears, driving elements (e.g. SKF)",
    "28.22": "Lifting and handling equipment",
    "28.41": "Machine tools: metal forming",
    # 10–11 — Food & beverage
    "10.1": "Meat processing",
    "10.5": "Dairy products",
    "10.7": "Bakery products",
    "10.8": "Other food products",
    "11.0": "Beverages",
    # 20 — Chemicals
    "20.1": "Basic chemicals",
    "20.4": "Soap, detergents, cleaning",
    "20.5": "Other chemical products",
    "20.6": "Man-made fibres",
    # 21 — Pharma
    "21.10": "Basic pharmaceutical products",
    "21.20": "Pharmaceutical preparations",
}

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def shoelace_area_m2(coords: list[tuple[float, float]]) -> float:
    """Approximate area in m² from a list of (lon, lat) using the shoelace formula."""
    if len(coords) < 3:
        return 0.0
    mean_lat = sum(c[1] for c in coords) / len(coords)
    lat_m = 111_320  # metres per degree latitude
    lon_m = 111_320 * math.cos(math.radians(mean_lat))
    area = 0.0
    n = len(coords)
    for i in range(n):
        j = (i + 1) % n
        xi, yi = coords[i][0] * lon_m, coords[i][1] * lat_m
        xj, yj = coords[j][0] * lon_m, coords[j][1] * lat_m
        area += xi * yj - xj * yi
    return abs(area) / 2.0


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    """Great-circle distance in metres between two WGS84 points."""
    R = 6_371_000
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = math.radians(lat2 - lat1)
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.atan2(math.sqrt(a), math.sqrt(1 - a))


CHARGING_NODES = [
    {"name": "Rosersberg",  "lat": 59.833, "lon": 17.897, "type": "full"},
    {"name": "Eskilstuna",  "lat": 59.366, "lon": 16.502, "type": "full"},
    {"name": "Norrköping",  "lat": 58.570, "lon": 16.150, "type": "full"},
    {"name": "Varberg",     "lat": 57.106, "lon": 12.251, "type": "full"},
    {"name": "Borås",       "lat": 57.721, "lon": 12.940, "type": "small"},
    {"name": "Ljungby",     "lat": 56.833, "lon": 13.933, "type": "small"},
    {"name": "Markaryd",    "lat": 56.461, "lon": 13.594, "type": "small"},
]


def classify_charging_node(lat: float, lon: float) -> str:
    """Return 'yes' (full station ≤20 km), 'near' (small station ≤20 km), or 'no'."""
    if not lat or not lon:
        return "no"
    min_dist_km = float("inf")
    nearest = CHARGING_NODES[0]
    for node in CHARGING_NODES:
        dist = haversine_m(lat, lon, node["lat"], node["lon"]) / 1000
        if dist < min_dist_km:
            min_dist_km = dist
            nearest = node
    if min_dist_km <= 20:
        return "yes" if nearest["type"] == "full" else "near"
    return "no"


def _normalise_nace(code: str) -> str:
    """Convert ABPI 5-digit NACE format '52100' → SNI dot format '52.10'."""
    code = code.strip()
    if not code.isdigit() or len(code) < 4:
        return code
    return f"{code[:2]}.{code[2:4]}"


def _sni_division(sni_code: str) -> str:
    """Extract the 2-digit division from an SNI code like '46.43' → '46'."""
    if not sni_code:
        return ""
    return sni_code.split(".")[0].zfill(2)


def infer_freight_type(sni_code: str) -> str:
    if not sni_code:
        return "unknown"
    div = _sni_division(sni_code)
    if not div.isdigit():
        return "unknown"
    d = int(div)
    if 10 <= d <= 11:  # food & beverage mfg
        return "food"
    if d == 20:  # chemical mfg
        return "hazmat"
    if d == 21:  # pharma
        return "pharma"
    return "dry_van"


def is_compatible(freight_type: str) -> bool:
    return freight_type in ("dry_van", "unknown")


def is_target_division(sni_code: str) -> bool:
    """True if SNI is in the target set or unknown (kept for later scoring)."""
    if not sni_code:
        return True  # unknown — keep, scorer handles conservatively
    return _sni_division(sni_code) in TARGET_DIVISIONS


def is_retail(sni_code: str) -> bool:
    """True if the SNI indicates a retail/storefront — always drop these."""
    if not sni_code:
        return False
    return _sni_division(sni_code) in RETAIL_DIVISIONS


def get_sni_weight(sni_code: str) -> float:
    """Manual prior weight for scoring based on 2-digit SNI division."""
    if not sni_code:
        return 0.50  # unknown — neutral
    return SNI_WEIGHTS.get(_sni_division(sni_code), 0.50)


def compute_volume_score(row: dict) -> float:
    """Data-driven volume proxy combining employee count and facility area.

    Returns a float 0.0–1.0. Weights: area 60%, employees 40%.
    Area is more directly tied to freight throughput than headcount
    for logistics facilities.
    """
    employees = float(row.get("employee_count") or 0)
    emp_norm = min(employees / 5_000, 1.0)

    area = float(row.get("facility_area_m2") or 0)
    area_norm = min(area / 120_000, 1.0)

    return round(0.4 * emp_norm + 0.6 * area_norm, 4)


def get_sni_activity(sni_code: str) -> str:
    """Human-readable activity label for an SNI code, or empty string."""
    if not sni_code:
        return ""
    # Try exact match first (e.g. "52.10"), then prefix (e.g. "46.4")
    if sni_code in SNI_ACTIVITIES:
        return SNI_ACTIVITIES[sni_code]
    # Try with one decimal level: "46.43" → "46.4"
    prefix = sni_code.rsplit(".", 1)
    if len(prefix) == 2 and len(prefix[1]) > 1:
        short = f"{prefix[0]}.{prefix[1][0]}"
        if short in SNI_ACTIVITIES:
            return SNI_ACTIVITIES[short]
    return ""


_BUILDING_MAP = {
    "warehouse": "warehouse",
    "industrial": "unknown",
    "manufacture": "manufacture",
}


def map_building_tag(tag: str) -> str:
    return _BUILDING_MAP.get(tag, "unknown")


def _empty_candidate() -> dict:
    return {col: "" for col in CSV_COLUMNS}


def _http_get(
    url: str,
    params: dict | None = None,
    headers: dict | None = None,
    timeout: int = 15,
) -> requests.Response | None:
    hdrs = {"User-Agent": USER_AGENT}
    if headers:
        hdrs.update(headers)
    for attempt in range(3):
        try:
            resp = requests.get(url, params=params, headers=hdrs, timeout=timeout)
            if resp.status_code == 429:
                wait = 2 ** (attempt + 1)
                log.debug("HTTP 429 on %s — retrying in %ds", url.split("?")[0], wait)
                time.sleep(wait)
                continue
            resp.raise_for_status()
            return resp
        except requests.RequestException as exc:
            log.warning("HTTP GET %s failed: %s", url.split("?")[0], exc)
            return None
    return None


def _abpi_authenticate() -> str:
    """Exchange API key for a Bearer token via OAuth. Returns token or empty string."""
    if not (ABPI_API_KEY and ABPI_EMAIL and ABPI_CLIENT_NAME):
        return ""
    try:
        resp = requests.post(
            f"{ABPI_BASE}/oauth/token",
            json={"api_key": ABPI_API_KEY, "email": ABPI_EMAIL, "client_name": ABPI_CLIENT_NAME},
            headers={"User-Agent": USER_AGENT, "Content-Type": "application/json"},
            timeout=15,
        )
        resp.raise_for_status()
        token = resp.json().get("access_token", "")
        if token:
            log.info("ABPI OAuth: obtained Bearer token (expires in %ss)", resp.json().get("expires_in", "?"))
        return token
    except requests.RequestException as exc:
        log.warning("ABPI OAuth token exchange failed: %s", exc)
        return ""


class AbpiRateLimited(Exception):
    """Raised when ABPI rate limiting persists after retries + long backoff."""


def _abpi_get(url: str, params: dict | None = None) -> requests.Response | None:
    """ABPI request with optional Bearer auth and retry on 429.

    Raises AbpiRateLimited if a 60s backoff still doesn't help.
    """
    global _abpi_bearer_token  # noqa: PLW0603
    hdrs: dict[str, str] = {"User-Agent": USER_AGENT}
    if _abpi_bearer_token:
        hdrs["Authorization"] = f"Bearer {_abpi_bearer_token}"

    max_retries = 3
    for attempt in range(max_retries + 1):
        try:
            resp = requests.get(url, params=params, headers=hdrs, timeout=15)
            if resp.status_code == 429:
                wait = min(2 ** (attempt + 2), 30)
                retry_after = resp.headers.get("Retry-After")
                if retry_after and retry_after.isdigit():
                    wait = int(retry_after)
                if attempt < max_retries:
                    log.info("ABPI 429 — retrying in %ds (attempt %d/%d)", wait, attempt + 1, max_retries)
                    time.sleep(wait)
                    continue
                # Last resort: 60s backoff
                log.warning("ABPI 429 — attempting 60s backoff before giving up")
                time.sleep(60)
                resp = requests.get(url, params=params, headers=hdrs, timeout=15)
                if resp.status_code == 429:
                    raise AbpiRateLimited(
                        "ABPI rate limit persists after 60s backoff — "
                        "stopping enrichment to preserve partial results"
                    )
                resp.raise_for_status()
                return resp
            resp.raise_for_status()
            return resp
        except requests.RequestException as exc:
            log.warning("ABPI GET %s failed: %s", url.split("?")[0], exc)
            return None
    return None


# ---------------------------------------------------------------------------
# Cache helpers
# ---------------------------------------------------------------------------


def _cache_path(name: str) -> Path:
    return CACHE_DIR / f"{name}.json"


def _load_cache(name: str) -> list[dict] | None:
    p = _cache_path(name)
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        log.info("Loaded %d cached rows from %s", len(data), p.name)
        return data
    except (json.JSONDecodeError, OSError) as exc:
        log.warning("Cache read failed for %s: %s", p.name, exc)
        return None


def _save_cache(name: str, data: list[dict]) -> None:
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    p = _cache_path(name)
    p.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    log.info("Cached %d rows to %s", len(data), p.name)


# ---------------------------------------------------------------------------
# Step 1 — Overpass
# ---------------------------------------------------------------------------


def query_overpass() -> list[dict]:
    """Query OSM Overpass for named industrial/warehouse buildings along E20."""
    query = f"""
[out:json][timeout:180];
(
  way["building"="warehouse"]({BBOX});
  way["building"="industrial"]({BBOX});
  way["building"="manufacture"]({BBOX});
  way["landuse"="industrial"]["name"]({BBOX});
);
out center tags;
"""
    log.info("Querying Overpass API (may take a minute)…")
    try:
        resp = requests.post(
            OVERPASS_URL,
            data={"data": query},
            headers={"User-Agent": USER_AGENT},
            timeout=200,
        )
        resp.raise_for_status()
    except requests.RequestException as exc:
        log.warning("Overpass query failed: %s", exc)
        return []

    elements = resp.json().get("elements", [])
    log.info("Overpass returned %d elements", len(elements))

    candidates: list[dict] = []
    for el in elements:
        tags = el.get("tags", {})
        name = (tags.get("operator") or tags.get("name") or "").strip()
        if not looks_like_company(name):
            continue

        geom = el.get("geometry", [])
        if geom:
            coords = [(p["lon"], p["lat"]) for p in geom]
            lat = sum(c[1] for c in coords) / len(coords)
            lon = sum(c[0] for c in coords) / len(coords)
            area = int(shoelace_area_m2(coords))
        elif "center" in el:
            lat = el["center"]["lat"]
            lon = el["center"]["lon"]
            area = 0
        else:
            continue

        building_tag = tags.get("building", tags.get("landuse", "unknown"))
        cand = _empty_candidate()
        cand.update(
            company_name=name,
            address=tags.get("addr:street", ""),
            city=tags.get("addr:city", ""),
            postcode=tags.get("addr:postcode", ""),
            lat=round(lat, 6),
            lon=round(lon, 6),
            facility_type=map_building_tag(building_tag),
            facility_area_m2=area,
            freight_type="unknown",
            compatible=True,
            source="osm",
        )
        candidates.append(cand)

    log.info("Kept %d named OSM facilities", len(candidates))
    return candidates


# ---------------------------------------------------------------------------
# Step 2 — Nominatim (fill missing cities)
# ---------------------------------------------------------------------------


def reverse_geocode_city(lat: float, lon: float) -> str:
    resp = _http_get(
        f"{NOMINATIM_URL}/reverse",
        params={"lat": lat, "lon": lon, "format": "json"},
    )
    time.sleep(1.0)  # respect 1 req/s limit
    if resp is None:
        return ""
    addr = resp.json().get("address", {})
    return addr.get("city") or addr.get("town") or addr.get("municipality", "")


def fill_missing_cities(candidates: list[dict], max_calls: int = 30) -> None:
    calls = 0
    for cand in candidates:
        if cand["city"] or cand["source"] != "osm":
            continue
        if calls >= max_calls:
            break
        city = reverse_geocode_city(cand["lat"], cand["lon"])
        if city:
            cand["city"] = city
        calls += 1
    log.info("Reverse-geocoded %d candidates for city names", calls)


# ---------------------------------------------------------------------------
# Step 3 — ABPI enrichment
# ---------------------------------------------------------------------------


ABPI_WORKERS = 3  # parallel threads for ABPI calls (3 balances speed vs burst limits)


def _enrich_one(cand: dict) -> dict | None:
    """Enrich a single candidate via ABPI. Returns enriched dict or None."""
    if not cand.get("company_name"):
        return None
    if cand["source"] == "osm" and not looks_like_company(cand["company_name"]):
        return None

    org_number = cand.get("org_number") or ""
    if not org_number:
        resp = _abpi_get(f"{ABPI_BASE}/search", params={"query": cand["company_name"]})
        if resp is None:
            return None
        try:
            data = resp.json()
            results = data.get("results", []) if isinstance(data, dict) else []
        except ValueError:
            return None
        if not results:
            return None
        org_number = results[0].get("organization_number", "")
        if not org_number:
            return None

    detail_resp = _abpi_get(f"{ABPI_BASE}/{org_number}/data")
    if detail_resp is None:
        return None
    try:
        detail = detail_resp.json()
    except ValueError:
        return None

    cand["org_number"] = org_number

    # SNI from nace_industries (preferred) or current_industry
    sni_code = ""
    nace = detail.get("nace_industries", [])
    if isinstance(nace, list) and nace:
        sni_code = _normalise_nace(nace[0].get("code", ""))
    if not sni_code:
        industry = detail.get("current_industry", {})
        if isinstance(industry, dict):
            sni_code = _normalise_nace(industry.get("code", ""))

    if sni_code:
        cand["sni_code"] = sni_code
        cand["sni_activity"] = get_sni_activity(sni_code)
        cand["sni_weight"] = get_sni_weight(sni_code)
        ft = infer_freight_type(sni_code)
        cand["freight_type"] = ft
        cand["compatible"] = is_compatible(ft)

    # Address
    addresses = detail.get("addresses", {})
    visitor = addresses.get("visitor_address", {}) if isinstance(addresses, dict) else {}
    if isinstance(visitor, dict):
        for field, key in [("address", "address_line"), ("postcode", "zip_code"), ("city", "post_place")]:
            if visitor.get(key):
                cand[field] = visitor[key]

    # Coordinates
    location = detail.get("location", {})
    coord_list = location.get("coordinates", []) if isinstance(location, dict) else []
    if coord_list and isinstance(coord_list, list):
        c = coord_list[0]
        if c.get("xcoordinate") and c.get("ycoordinate"):
            cand["lon"] = round(float(c["xcoordinate"]), 6)
            cand["lat"] = round(float(c["ycoordinate"]), 6)

    # Financial / size fields
    fin = detail.get("financial_summary") or {}
    cand["revenue_sek"] = fin.get("revenue") or ""
    cand["turnover_band"] = fin.get("estimated_turnover") or ""
    cand["employee_count"] = detail.get("number_of_employees") or ""
    cand["number_of_vehicles"] = detail.get("number_of_vehicles") or ""

    return cand


def enrich_abpi(candidates: list[dict]) -> list[dict]:
    """Enrich candidates with ABPI data using parallel workers.

    Returns only candidates that were successfully enriched (found in ABPI).
    Non-OSM candidates (e.g. seed) that fail enrichment are kept anyway.
    """
    global _abpi_bearer_token  # noqa: PLW0603
    if ABPI_API_KEY and ABPI_EMAIL and ABPI_CLIENT_NAME and not _abpi_bearer_token:
        _abpi_bearer_token = _abpi_authenticate()

    enriched_indices: set[int] = set()
    pbar = tqdm(total=len(candidates), desc="ABPI enrichment", unit="co")

    with ThreadPoolExecutor(max_workers=ABPI_WORKERS) as pool:
        future_to_idx = {pool.submit(_enrich_one, candidates[i]): i for i in range(len(candidates))}
        for future in as_completed(future_to_idx):
            idx = future_to_idx[future]
            pbar.update(1)
            try:
                result = future.result()
                if result is not None:
                    candidates[idx] = result
                    enriched_indices.add(idx)
            except AbpiRateLimited:
                log.warning("ABPI 429 persistent for '%s' — skipping", candidates[idx].get("company_name", "?"))
            except Exception as exc:  # noqa: BLE001
                log.warning("ABPI worker error for '%s': %s", candidates[idx].get("company_name", "?"), exc)

    pbar.close()

    not_enriched = sum(1 for i in range(len(candidates)) if candidates[i]["source"] == "osm" and i not in enriched_indices)
    result = [c for i, c in enumerate(candidates) if c["source"] != "osm" or i in enriched_indices]
    log.info(
        "ABPI enrichment done — %d enriched, %d OSM candidates dropped (no ABPI match)",
        len(enriched_indices), not_enriched,
    )
    return result


# ---------------------------------------------------------------------------
# Step 4 — OSRM detour
# ---------------------------------------------------------------------------


def _osrm_route_duration(waypoints: list[tuple[float, float]]) -> float | None:
    """Return route duration in seconds for ordered (lon, lat) waypoints."""
    coords_str = ";".join(f"{lon},{lat}" for lon, lat in waypoints)
    resp = _http_get(f"{OSRM_BASE}/{coords_str}", params={"overview": "false"})
    if resp is None:
        return None
    try:
        return resp.json()["routes"][0]["duration"]
    except (KeyError, IndexError):
        return None


OSRM_WORKERS = 5  # parallel threads for OSRM calls


def _compute_one_detour(cand: dict, base_duration: float) -> tuple[dict, float]:
    """Compute detour for a single candidate. Returns (cand, detour_min)."""
    if not cand.get("lat") or not cand.get("lon"):
        return cand, 0.0
    dur = _osrm_route_duration(
        [
            (GOTHENBURG_LON, GOTHENBURG_LAT),
            (cand["lon"], cand["lat"]),
            (STOCKHOLM_LON, STOCKHOLM_LAT),
        ]
    )
    if dur is not None:
        return cand, round((dur - base_duration) / 60, 1)
    return cand, 999.0


def compute_detours(candidates: list[dict]) -> list[dict]:
    base = _osrm_route_duration(
        [(GOTHENBURG_LON, GOTHENBURG_LAT), (STOCKHOLM_LON, STOCKHOLM_LAT)]
    )
    if base is None:
        log.error("Cannot compute detours — base route request failed")
        return candidates
    log.info("Base route duration: %.1f min", base / 60)

    pbar = tqdm(total=len(candidates), desc="OSRM detours", unit="rt")
    with ThreadPoolExecutor(max_workers=OSRM_WORKERS) as pool:
        future_to_idx = {
            pool.submit(_compute_one_detour, candidates[i], base): i
            for i in range(len(candidates))
        }
        for future in as_completed(future_to_idx):
            idx = future_to_idx[future]
            pbar.update(1)
            try:
                _, detour = future.result()
                candidates[idx]["detour_min"] = detour
            except Exception as exc:  # noqa: BLE001
                log.warning("OSRM error for '%s': %s", candidates[idx].get("company_name", "?"), exc)
                candidates[idx]["detour_min"] = 999.0
    pbar.close()

    return candidates


# ---------------------------------------------------------------------------
# Step 5 — Seed candidates
# ---------------------------------------------------------------------------


def get_seed_candidates() -> list[dict]:
    out: list[dict] = []
    for seed in SEED_COMPANIES:
        cand = _empty_candidate()
        cand.update(seed)
        cand["compatible"] = is_compatible(seed.get("freight_type", "unknown"))
        cand["source"] = "seed"
        cand.setdefault("facility_area_m2", 0)
        cand.setdefault("detour_min", 0.0)
        sni = cand.get("sni_code", "")
        cand["sni_weight"] = get_sni_weight(sni)
        cand["sni_activity"] = get_sni_activity(sni)
        out.append(cand)
    return out


# ---------------------------------------------------------------------------
# Step 6 — Deduplication
# ---------------------------------------------------------------------------


def _field_count(row: dict) -> int:
    return sum(1 for v in row.values() if v not in ("", 0, 0.0, None, False))


def deduplicate(candidates: list[dict]) -> list[dict]:
    # Pass 1: exact (name, city) dedup — keep the row with more data.
    seen: dict[tuple[str, str], dict] = {}
    for cand in candidates:
        key = (cand["company_name"].lower().strip(), str(cand.get("city", "")).lower().strip())
        if key in seen:
            existing = seen[key]
            if _field_count(cand) > _field_count(existing):
                # Carry forward useful fields from existing row.
                for f in ("facility_area_m2", "org_number", "sni_code"):
                    if existing.get(f) and not cand.get(f):
                        cand[f] = existing[f]
                seen[key] = cand
        else:
            seen[key] = cand

    deduped = list(seen.values())

    # Pass 2: proximity merge (200 m + shared name prefix).
    drop = set()
    for i in range(len(deduped)):
        if i in drop:
            continue
        for j in range(i + 1, len(deduped)):
            if j in drop:
                continue
            dist = haversine_m(deduped[i]["lat"], deduped[i]["lon"], deduped[j]["lat"], deduped[j]["lon"])
            if dist < 200:
                ni = deduped[i]["company_name"].lower()[:10]
                nj = deduped[j]["company_name"].lower()[:10]
                if ni.startswith(nj[:5]) or nj.startswith(ni[:5]):
                    for f in ("facility_area_m2", "org_number", "sni_code"):
                        if deduped[j].get(f) and not deduped[i].get(f):
                            deduped[i][f] = deduped[j][f]
                    drop.add(j)

    result = [d for i, d in enumerate(deduped) if i not in drop]
    removed = len(candidates) - len(result)
    if removed:
        log.info("Deduplication removed %d rows", removed)
    return result


# ---------------------------------------------------------------------------
# Step 7 — Filtering
# ---------------------------------------------------------------------------


def filter_candidates(candidates: list[dict]) -> list[dict]:
    before = len(candidates)
    filtered = []
    for cand in candidates:
        if not cand.get("lat") or not cand.get("lon"):
            continue
        detour = cand.get("detour_min", 999)
        if (float(detour) if detour != "" else 999) > 60:
            continue
        name = str(cand.get("company_name", "")).lower().strip()
        if not name or name in GENERIC_NAMES:
            continue
        filtered.append(cand)
    log.info("Filtering: %d → %d rows", before, len(filtered))
    return filtered


# ---------------------------------------------------------------------------
# Output
# ---------------------------------------------------------------------------


def write_csv(candidates: list[dict], path: str = "data/candidates_raw.csv") -> None:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS, extrasaction="ignore")
        writer.writeheader()
        for cand in candidates:
            writer.writerow({k: cand.get(k, "") for k in CSV_COLUMNS})
    log.info("Wrote %d rows to %s", len(candidates), path)


def print_summary(candidates: list[dict]) -> None:
    print("\n--- Pipeline Summary ---")
    print(f"Total candidates: {len(candidates)}")
    by_source: dict[str, int] = {}
    for c in candidates:
        src = c.get("source", "unknown")
        by_source[src] = by_source.get(src, 0) + 1
    for src, count in sorted(by_source.items()):
        print(f"  {src}: {count}")
    with_sni = sum(1 for c in candidates if c.get("sni_code"))
    with_detour = sum(1 for c in candidates if c.get("detour_min") and c["detour_min"] > 0)
    compatible_count = sum(1 for c in candidates if c.get("compatible"))
    print(f"Rows with sni_code: {with_sni}")
    print(f"Rows with detour_min: {with_detour}")
    print(f"Compatible rows: {compatible_count}")

    # Breakdown by SNI division
    by_div: dict[str, int] = {}
    for c in candidates:
        div = _sni_division(c.get("sni_code", "")) or "unknown"
        by_div[div] = by_div.get(div, 0) + 1
    if by_div:
        print("By SNI division:")
        for div, count in sorted(by_div.items()):
            label = SNI_WEIGHTS.get(div, "")
            desc = f" (weight {label})" if label else ""
            print(f"  {div}: {count}{desc}")
    print("------------------------\n")


# ---------------------------------------------------------------------------
# Debug map
# ---------------------------------------------------------------------------


def _fetch_route_geometry() -> list[list[float]]:
    """Fetch the GBG→STK route polyline from OSRM as [[lat,lon], …]."""
    resp = _http_get(
        f"{OSRM_BASE}/{GOTHENBURG_LON},{GOTHENBURG_LAT};{STOCKHOLM_LON},{STOCKHOLM_LAT}",
        params={"overview": "full", "geometries": "geojson"},
    )
    if resp is None:
        return [[GOTHENBURG_LAT, GOTHENBURG_LON], [STOCKHOLM_LAT, STOCKHOLM_LON]]
    try:
        coords = resp.json()["routes"][0]["geometry"]["coordinates"]
        # GeoJSON is [lon,lat] — flip to [lat,lon] for Leaflet
        return [[c[1], c[0]] for c in coords]
    except (KeyError, IndexError):
        return [[GOTHENBURG_LAT, GOTHENBURG_LON], [STOCKHOLM_LAT, STOCKHOLM_LON]]


def write_debug_map(candidates: list[dict], path: str = "debug_map.html") -> None:
    """Write a standalone Leaflet HTML map of all candidates + base route."""
    route_coords = _fetch_route_geometry()

    # Build marker data for JS
    markers = []
    for c in candidates:
        if not c.get("lat") or not c.get("lon"):
            continue
        compatible = c.get("compatible", False)
        source = c.get("source", "")
        markers.append({
            "lat": c["lat"],
            "lon": c["lon"],
            "name": c.get("company_name", "?"),
            "city": c.get("city", ""),
            "sni_code": c.get("sni_code", ""),
            "sni_activity": c.get("sni_activity", ""),
            "sni_weight": c.get("sni_weight", ""),
            "facility_type": c.get("facility_type", ""),
            "facility_area_m2": c.get("facility_area_m2", 0),
            "detour_min": c.get("detour_min", ""),
            "freight_type": c.get("freight_type", ""),
            "compatible": compatible,
            "source": source,
        })

    markers_json = json.dumps(markers)
    route_json = json.dumps(route_coords)

    page = f"""\
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Backhaul Candidates — Debug Map</title>
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  body {{ margin: 0; font-family: system-ui, sans-serif; }}
  #map {{ height: 100vh; }}
  .legend {{
    background: white; padding: 10px 14px; border-radius: 6px;
    box-shadow: 0 1px 4px rgba(0,0,0,.3); line-height: 1.6; font-size: 13px;
  }}
  .legend i {{
    width: 14px; height: 14px; display: inline-block; margin-right: 6px;
    border-radius: 50%; vertical-align: middle;
  }}
  .popup-table {{ font-size: 12px; border-collapse: collapse; }}
  .popup-table td {{ padding: 2px 6px; }}
  .popup-table td:first-child {{ font-weight: 600; color: #555; white-space: nowrap; }}
</style>
</head>
<body>
<div id="map"></div>
<script>
const markers = {markers_json};
const routeCoords = {route_json};

const map = L.map("map").setView([58.5, 15.0], 7);
L.tileLayer("https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png", {{
  attribution: "&copy; OpenStreetMap contributors",
  maxZoom: 18,
}}).addTo(map);

// Base route
L.polyline(routeCoords, {{ color: "#2563eb", weight: 4, opacity: 0.7 }}).addTo(map)
  .bindTooltip("GBG → STK base route (E20)", {{ sticky: true }});

// Endpoint markers
L.circleMarker([{GOTHENBURG_LAT}, {GOTHENBURG_LON}], {{
  radius: 9, color: "#111", fillColor: "#111", fillOpacity: 1,
}}).addTo(map).bindTooltip("Gothenburg (origin)");
L.circleMarker([{STOCKHOLM_LAT}, {STOCKHOLM_LON}], {{
  radius: 9, color: "#111", fillColor: "#111", fillOpacity: 1,
}}).addTo(map).bindTooltip("Stockholm (destination)");

// Colour scheme
function markerColor(m) {{
  if (m.source === "seed") return "#f59e0b";  // amber
  if (!m.compatible) return "#ef4444";          // red
  return "#22c55e";                             // green
}}

// Candidate markers
const group = L.featureGroup();
markers.forEach(m => {{
  const color = markerColor(m);
  const circle = L.circleMarker([m.lat, m.lon], {{
    radius: 7, color: color, fillColor: color, fillOpacity: 0.85, weight: 1.5,
  }});
  const rows = [
    ["Company", m.name],
    ["City", m.city],
    ["Source", m.source],
    ["SNI", m.sni_code ? m.sni_code + " — " + m.sni_activity : "unknown"],
    ["SNI weight", m.sni_weight || "—"],
    ["Facility", m.facility_type],
    ["Area m²", m.facility_area_m2 || "—"],
    ["Detour", m.detour_min !== "" ? m.detour_min + " min" : "—"],
    ["Freight", m.freight_type],
    ["Compatible", m.compatible ? "yes" : "no"],
  ].map(([k, v]) => "<tr><td>" + k + "</td><td>" + v + "</td></tr>").join("");
  circle.bindPopup("<table class='popup-table'>" + rows + "</table>", {{ maxWidth: 320 }});
  circle.addTo(group);
}});
group.addTo(map);

// Legend
const legend = L.control({{ position: "bottomright" }});
legend.onAdd = function() {{
  const div = L.DomUtil.create("div", "legend");
  div.innerHTML =
    "<b>Candidates (" + markers.length + ")</b><br>" +
    "<i style='background:#22c55e'></i> Compatible (OSM/ABPI)<br>" +
    "<i style='background:#ef4444'></i> Incompatible<br>" +
    "<i style='background:#f59e0b'></i> Seed (known partner)<br>" +
    "<i style='background:#111'></i> Route endpoints";
  return div;
}};
legend.addTo(map);

// Fit bounds to show everything
if (markers.length) {{
  map.fitBounds(group.getBounds().pad(0.1));
}}
</script>
</body>
</html>"""

    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    log.info("Wrote debug map to %s", path)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Scrape backhaul candidates along the E20 corridor"
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Only run seed list + OSRM (skip Overpass & ABPI)",
    )
    parser.add_argument(
        "--test",
        action="store_true",
        help="Filter to 10 known test companies before ABPI enrichment",
    )
    parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Ignore cached results from previous runs",
    )
    args = parser.parse_args()
    use_cache = not args.no_cache

    candidates: list[dict] = []

    if not args.dry_run:
        # Step 1 — Overpass (cache: slow query, stable results)
        cached_osm = _load_cache("step1_overpass") if use_cache else None
        if cached_osm is not None:
            candidates = cached_osm
        else:
            log.info("=== Step 1: Overpass query ===")
            osm_candidates = query_overpass()
            candidates.extend(osm_candidates)
            log.info("=== Step 2: Fill missing cities (Nominatim) ===")
            fill_missing_cities(candidates)
            if candidates:
                _save_cache("step1_overpass", candidates)

        if args.test:
            log.info("=== Step 2b: Test filter — keeping only known candidates ===")
            before = len(candidates)
            candidates = [c for c in candidates if matches_test_company(c.get("company_name", ""))]
            log.info(
                "Test filter: kept %d / %d candidates matching TEST_COMPANIES",
                len(candidates),
                before,
            )
            for c in candidates:
                log.info("  matched: %s (%s)", c["company_name"], c.get("city", ""))

        # Step 3 — ABPI enrichment (cache: rate-limited API)
        cache_key = "step3_abpi_test" if args.test else "step3_abpi"
        cached_abpi = _load_cache(cache_key) if use_cache else None
        if cached_abpi is not None:
            candidates = cached_abpi
        else:
            log.info("=== Step 3: ABPI enrichment ===")
            candidates = enrich_abpi(candidates)

            # Apply freight-type inference and SNI metadata for enriched rows.
            for cand in candidates:
                sni = cand["sni_code"]
                if sni and cand["freight_type"] == "unknown":
                    cand["freight_type"] = infer_freight_type(sni)
                    cand["compatible"] = is_compatible(cand["freight_type"])
                if sni:
                    cand["sni_weight"] = get_sni_weight(sni)
                    cand["sni_activity"] = get_sni_activity(sni)
            if candidates:
                _save_cache(cache_key, candidates)

    else:
        log.info("Dry-run mode — skipping Overpass and ABPI")

    log.info("=== Step 4: Seed candidates ===")
    candidates.extend(get_seed_candidates())

    # Enrich seed candidates with ABPI data (addresses, financials) if not in dry-run
    if not args.dry_run:
        log.info("=== Step 4b: ABPI enrichment for seed candidates ===")
        seed_only = [c for c in candidates if c["source"] == "seed" and not c.get("address")]
        if seed_only:
            enriched_seeds = enrich_abpi(seed_only)
            # Merge enriched data back into candidates
            seed_by_name = {c["company_name"]: c for c in enriched_seeds}
            for cand in candidates:
                if cand["source"] == "seed" and cand["company_name"] in seed_by_name:
                    enriched = seed_by_name[cand["company_name"]]
                    for k, v in enriched.items():
                        if v and not cand.get(k):
                            cand[k] = v

    log.info("=== Step 5: OSRM detour computation ===")
    candidates = compute_detours(candidates)

    log.info("=== Step 6: Deduplication ===")
    candidates = deduplicate(candidates)

    log.info("=== Step 7: Filtering ===")
    candidates = filter_candidates(candidates)

    log.info("=== Step 8: Compute volume scores ===")
    for cand in candidates:
        cand["volume_score"] = compute_volume_score(cand)

    write_csv(candidates)
    write_debug_map(candidates)
    print_summary(candidates)


if __name__ == "__main__":
    main()
