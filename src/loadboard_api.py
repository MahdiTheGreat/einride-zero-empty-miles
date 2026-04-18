"""
loadboard_api.py — Mock stochastic freight loadboard API client.

In real freight exchanges (TimoCom, DAT, Teleroute), you query available loads
by commodity category code. The Swedish SNI division code (2-digit prefix, e.g.
"49", "52") is the natural analog: it encodes industry → freight type → likely
cargo characteristics.

Real API flow (TimoCom Smart API example):
  POST /freight-exchange/v1/search
  Body: { "commodityCode": "49", "originCountry": "SE", ... }
  → returns a list of load offers, each with weight, dims, route, price.

This module mocks that behaviour stochastically so the rest of the pipeline
works end-to-end during the hackathon. Swap `_mock_fetch` for a real HTTP
call when you have credentials.
"""

from __future__ import annotations

import random
import uuid
import datetime
from dataclasses import dataclass, field
from typing import TypeAlias

# ---------------------------------------------------------------------------
# Domain types
# ---------------------------------------------------------------------------

SniCode: TypeAlias = str  # e.g. "49", "52.10", "46.43"


@dataclass
class LoadAd:
    """A single freight load advertisement from the exchange."""

    ad_id: str
    sni_code: SniCode
    cargo_description: str
    weight_kg: int
    volume_m3: float
    equipment_type: str         # matches CSV "freight_type" vocab
    pickup_city: str            # on Stockholm→Gothenburg corridor (E20)
    pickup_lat: float
    pickup_lon: float
    destination: str            # always Gothenburg for backhaul relevance
    detour_budget_min: int      # max detour the shipper allows (minutes)
    price_sek: int
    posted_at: str              # ISO-8601 datetime string
    expires_at: str
    compatible_electric: bool   # no cold-chain / hazmat constraints


@dataclass
class SniLoadResult:
    """Aggregated result for one SNI code query."""

    sni_code: SniCode
    ads: list[LoadAd]
    ad_count: int = field(init=False)

    def __post_init__(self) -> None:
        self.ad_count = len(self.ads)


# ---------------------------------------------------------------------------
# Einride Vehicle Constraints
# ---------------------------------------------------------------------------
# Einride AET / Pods generally support ~15 EUR pallets and ~16 tonnes of payload
EINRIDE_MAX_WEIGHT_KG = 16_000
EINRIDE_MAX_VOLUME_M3 = 33.0

# ---------------------------------------------------------------------------
# SNI → cargo domain knowledge  (mirrors SNI Weight Reference in CLAUDE.md)
# ---------------------------------------------------------------------------

# Corridor cities + approximate coords (E20: Stockholm → Gothenburg)
_CORRIDOR_NODES: list[tuple[str, float, float]] = [
    ("Stockholm",   59.333, 18.065),
    ("Eskilstuna",  59.370, 16.510),
    ("Norrköping",  58.587, 16.193),
    ("Linköping",   58.408, 15.625),
    ("Jönköping",   57.781, 14.157),
    ("Alingsås",    57.930, 12.533),
    ("Gothenburg",  57.706, 11.970),
]

_SNI_CATALOG: dict[str, dict] = {
    # division 49 — road freight / 3PLs
    "49": {
        "descriptions": [
            "Consolidated dry pallets (euro)", "LTL mixed freight",
            "Full truck groupage", "Return load – retail goods",
        ],
        "weight_range": (1_500, 24_000),
        "volume_range": (5.0, 70.0),
        "equipment": ["dry_van"],
        "compatible_electric": True,
    },
    # division 52 — warehousing & storage
    "52": {
        "descriptions": [
            "E-commerce parcels on pallets", "3PL outbound – consumer goods",
            "Ambient warehouse clearance", "Mixed SKU pallets",
        ],
        "weight_range": (1_000, 22_000),
        "volume_range": (4.0, 65.0),
        "equipment": ["dry_van"],
        "compatible_electric": True,
    },
    # division 29 — motor vehicle manufacturing (Volvo, Scania)
    "29": {
        "descriptions": [
            "Automotive spare parts", "Tires – bagged",
            "Engine components – crated", "Chassis sub-assemblies",
        ],
        "weight_range": (2_000, 24_000),
        "volume_range": (6.0, 75.0),
        "equipment": ["dry_van", "flatbed"],
        "compatible_electric": True,
    },
    # division 46 — wholesale trade / distribution centres
    "46": {
        "descriptions": [
            "Consumer electronics – palletised", "FMCG dry goods",
            "Retail DC outbound – dry", "Wholesale ambient freight",
        ],
        "weight_range": (800, 20_000),
        "volume_range": (3.0, 50.0),
        "equipment": ["dry_van"],
        "compatible_electric": True,
    },
    # division 28 — industrial machinery
    "28": {
        "descriptions": [
            "Industrial bearings – crated", "Machinery components",
            "Steel fabrications", "Precision parts – boxed",
        ],
        "weight_range": (2_500, 24_000),
        "volume_range": (4.0, 60.0),
        "equipment": ["dry_van", "flatbed"],
        "compatible_electric": True,
    },
    # division 10 — food & beverage mfg (incompatible: cold chain)
    "10": {
        "descriptions": [
            "Ambient food products", "Packaged beverages – ambient",
            "Dry food ingredients",
        ],
        "weight_range": (1_500, 22_000),
        "volume_range": (5.0, 60.0),
        "equipment": ["reefer"],          # cold-chain → incompatible
        "compatible_electric": False,
    },
    # division 20 — chemical manufacturing (incompatible: hazmat)
    "20": {
        "descriptions": [
            "Industrial chemicals – IBC totes", "Specialty chemicals – drummed",
            "Polymer granules",
        ],
        "weight_range": (3_000, 24_000),
        "volume_range": (4.0, 50.0),
        "equipment": ["hazmat_tanker"],   # hazmat → incompatible
        "compatible_electric": False,
    },
}

# Fallback catalog entry for unknown SNI codes
_FALLBACK_CATALOG: dict = {
    "descriptions": ["General freight", "Palletised mixed goods"],
    "weight_range": (1_000, 22_000),
    "volume_range": (4.0, 65.0),
    "equipment": ["dry_van"],
    "compatible_electric": True,
}


def _division(sni_code: SniCode) -> str:
    """Extract the 2-digit SNI division from any code format ("49.41" → "49")."""
    return sni_code.split(".")[0]


# ---------------------------------------------------------------------------
# Private: stochastic ad generator (the "exchange" internals)
# ---------------------------------------------------------------------------

def _mock_fetch(sni_code: SniCode, rng: random.Random) -> list[LoadAd]:
    """
    Simulate a loadboard API response for one SNI code.

    Stochastic model:
    - Number of ads ~ Poisson(λ), λ derived from SNI freight weight (CLAUDE.md).
    - Each ad's attributes are drawn independently from per-SNI distributions.
    - Pickup city sampled from E20 corridor nodes (biased toward Stockholm end
      for backhaul realism).
    """
    catalog = _SNI_CATALOG.get(_division(sni_code), _FALLBACK_CATALOG)

    # λ for Poisson: heavier freight SNIs have more ads
    _sni_lambda: dict[str, float] = {
        "52": 4.5, "49": 4.2, "29": 3.8, "46": 4.0,
        "28": 3.2, "10": 2.5, "20": 2.0,
    }
    lam = _sni_lambda.get(_division(sni_code), 3.0)

    # Poisson sample capped at 10 ads max per query
    n_ads = min(rng.choices(range(0, 12), weights=[
        # rough Poisson PMF weights for k=0..11 at given λ
        *(
            (lam ** k) * (2.718281828 ** -lam) / _factorial(k)
            for k in range(12)
        )
    ])[0], 10)

    now = datetime.datetime.utcnow()
    ads: list[LoadAd] = []

    for _ in range(n_ads):
        weight = rng.randint(*catalog["weight_range"])
        volume = round(rng.uniform(*catalog["volume_range"]), 1)
        equipment = rng.choice(catalog["equipment"])
        city, lat, lon = rng.choice(_CORRIDOR_NODES[:-1])  # exclude Gothenburg (dest)
        detour_budget = rng.choice([15, 20, 30, 45])
        posted_delta = datetime.timedelta(hours=rng.randint(0, 12))
        expires_delta = datetime.timedelta(hours=rng.randint(24, 72))
        price = int(weight * rng.uniform(0.12, 0.28))

        ads.append(LoadAd(
            ad_id=str(uuid.uuid4()),
            sni_code=sni_code,
            cargo_description=rng.choice(catalog["descriptions"]),
            weight_kg=weight,
            volume_m3=volume,
            equipment_type=equipment,
            pickup_city=city,
            pickup_lat=round(lat + rng.uniform(-0.05, 0.05), 4),
            pickup_lon=round(lon + rng.uniform(-0.05, 0.05), 4),
            destination="Gothenburg",
            detour_budget_min=detour_budget,
            price_sek=price,
            posted_at=(now - posted_delta).isoformat(),
            expires_at=(now + expires_delta).isoformat(),
            compatible_electric=catalog["compatible_electric"],
        ))

    return ads


def _factorial(n: int) -> int:
    """
    Helper function to calculate the factorial of n (n!).
    This is used as the denominator in the Poisson Probability Mass Function (PMF)
    formula: P(X=k) = (λ^k * e^-λ) / k!
    The Poisson distribution helps us simulate a realistic, stochastic number of 
    freight ads arriving over a given period of time for each SNI code.
    """
    result = 1
    for i in range(2, n + 1):
        result *= i
    return result


# ---------------------------------------------------------------------------
# Public: mock API entrypoint
# ---------------------------------------------------------------------------

def fetch_load_ads_by_sni(
    sni_codes: list[SniCode],
    seed: int | None = None,
) -> dict[SniCode, list[LoadAd]]:
    """
    Mock loadboard API: fetch available cargo load ads for a list of SNI codes.

    In production this would be a single authenticated POST to the exchange API
    (e.g. TimoCom Smart API, DAT Freight API) with the SNI/commodity codes as
    filter parameters, returning a JSON array of load offers.

    Args:
        sni_codes: List of SNI codes to query, e.g. ["49", "52.10", "46.43"].
                   The division (first 2 digits) is used as the lookup key.
        seed:      Optional random seed for reproducibility (useful in tests).

    Returns:
        Mapping of each input SNI code → list of LoadAd objects (may be empty).
    """
    rng = random.Random(seed)
    return {
        code: _mock_fetch(code, rng)
        for code in sni_codes
    }


# ---------------------------------------------------------------------------
# Public: result processor
# ---------------------------------------------------------------------------

def process_load_ads(
    raw: dict[SniCode, list[LoadAd]],
) -> list[SniLoadResult]:
    """
    Process raw API output into SniLoadResult objects.

    For each SNI code, wraps the ads list and calculates the ad count.
    Downstream pipeline can use `ad_count` as a signal of freight activity
    density for that industry segment — higher count → more opportunities
    → higher confidence in volume_weight prior.

    Args:
        raw: Output of fetch_load_ads_by_sni().

    Returns:
        List of SniLoadResult, one per queried SNI code, sorted by ad_count
        descending (most active segments first).
    """
    results = []
    for code, raw_ads in raw.items():
        # Filter out loads that physically do not fit in an Einride truck
        filtered_ads = [
            ad for ad in raw_ads
            if ad.weight_kg <= EINRIDE_MAX_WEIGHT_KG 
            and ad.volume_m3 <= EINRIDE_MAX_VOLUME_M3
        ]
        results.append(SniLoadResult(sni_code=code, ads=filtered_ads))
        
    results.sort(key=lambda r: r.ad_count, reverse=True)
    return results


# ---------------------------------------------------------------------------
# Convenience: single call combining both steps
# ---------------------------------------------------------------------------

def query_and_process(
    sni_codes: list[SniCode],
    seed: int | None = None,
) -> list[SniLoadResult]:
    """Fetch and process in one call. Entry point for the scoring pipeline."""
    raw = fetch_load_ads_by_sni(sni_codes, seed=seed)
    return process_load_ads(raw)


if __name__ == "__main__":
    # Test with SNI codes taken from backhaul_candidates.csv
    test_snis = [
        "49.41",  # Road freight (e.g. PostNord, DHL)
        "52.10",  # Warehousing/3PL (e.g. DB Schenker, Catena)
        "46.43",  # Wholesale electronics (e.g. Elgiganten)
        "29.10",  # Motor vehicle manufacturing (e.g. Volvo, Scania)
        "10.51",  # Food manufacturing (e.g. Oatly) - should have electric_compatible=False
    ]
    
    print(f"Querying mock API for SNI codes: {test_snis}...")
    test_results = query_and_process(test_snis)  # no seed → different result every run
    
    for result in test_results:
        print(f"\n{'='*50}")
        print(f"SNI: {result.sni_code} | Total Ads Found: {result.ad_count}")
        print(f"{'='*50}")
        
        if not result.ads:
            print("  (No ads available at this time)")
            continue
            
        for idx, ad in enumerate(result.ads, 1):
            print(f"  Ad #{idx} [{ad.ad_id[:8]}]")
            print(f"    Cargo:       {ad.cargo_description}")
            print(f"    Weight/Vol:  {ad.weight_kg:,} kg | {ad.volume_m3} m3")
            print(f"    Route:       {ad.pickup_city} -> {ad.destination}")
            print(f"    Detour max:  {ad.detour_budget_min} mins")
            print(f"    Payout:      {ad.price_sek:,} SEK")
            print(f"    EV ready:    {'Yes' if ad.compatible_electric else 'No (Needs specific trailer, e.g. ' + ad.equipment_type + ')'}")
            print("-" * 50)
