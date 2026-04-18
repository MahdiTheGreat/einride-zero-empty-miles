# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Hackathon project: static backhaul opportunity identification and scoring system for Einride's electric truck route between Gothenburg and Stockholm (~470 km via E20). Identifies candidate companies along the return corridor (Stockholm → Gothenburg) whose pickup location falls within a detour budget, scores them, and outputs a ranked list with a Leaflet map.

## Development Commands

```bash
# Install dependencies (use UV, never pip)
uv sync

# Run all tests
uv run pytest

# Run a single test file
uv run pytest tests/test_scoring.py

# Run a single test by name
uv run pytest -k "test_name"

# Lint
uv run ruff check .

# Format
uv run ruff format .

# Auto-fix lint issues
uv run ruff check --fix .
```

## Architecture

```
src/
  scrape.py             — Data pipeline: Overpass, ABPI, Nominatim, OSRM, filtering, dedup, CSV + debug map output
  rank_metrics.py       — BackhaulRanker scoring model (demand, feasibility, sustainability)
  generate_scored_map.py — Loads CSV, scores with BackhaulRanker, fetches OSRM detour routes, outputs scored_map.html
  postprocess.py        — Standalone CSV postprocessing (e.g. add simulated reliability column)
data/
  backhaul_candidates.csv — Scoring input (subset, partially synthetic)
  candidates_raw.csv      — Full pipeline output with all enriched fields
frontend_input/           — Standalone handoff folder for frontend dev (sample CSV, scored map, data guide)
```

### Pipeline flow (`uv run python src/scrape.py`)

1. Query OSM Overpass API for warehouse/industrial/manufacture buildings in bbox `56.0,12.5,59.5,18.5`
2. Fill missing cities via Nominatim reverse geocoding
3. Enrich with ABPI.se company data (SNI codes, addresses, financials) — parallel, with OAuth token auth
4. Merge seed candidates (known partners, ~25 entries)
5. Compute detour minutes via OSRM routing API (parallel, 5 workers)
6. Deduplicate by proximity (haversine) and name
7. Filter: drop no-lat/lon, detour > 60 min, generic/unnamed facilities
8. Compute volume scores (area 60% + employee count 40%)
9. Output: `data/candidates_raw.csv` + `debug_map.html`

CLI flags: `--dry-run` (seeds + OSRM only), `--test` (filter to 10 known companies), `--no-cache` (skip `.cache/` dir)

### Scored map (`uv run python src/generate_scored_map.py`)

1. Loads `data/backhaul_candidates.csv`, scores all candidates with `BackhaulRanker`
2. Fetches OSRM route geometry for base route + detour through each top-5 candidate
3. Outputs `scored_map.html`: Leaflet map with sized blobs, detour route polylines, delay labels, clickable popups

### Postprocessing (`uv run python src/postprocess.py`)

Adds a `reliability` column to `candidates_raw.csv`: simulated past-deal count (0–10), 50% zeros, rest uniform 1–10.

## Scoring Model (`rank_metrics.py` — `BackhaulRanker`)

```
final_score = (demand_score × feasibility) + (co2_saved_kg / 5)
```

### Demand score

```
demand_score = sum(10 × reliability × recency × specificity for each signal) + (area_m2 / 1000)
```

Quality weights: `reliability` (official=1.0, rumor=0.5), `recency` (new=1.0, old=0.3), `specificity` (logistic=1.0, generic=0.4)

### Feasibility

```
feasibility = (route_match × 0.6) + (capacity × 0.2) + charging_bonus
```

- `route_match = max(0, 1 - detour_min / 30)` — drops to 0 at 30 min detour
- Hard gate: feasibility = 0 if route_match < 0.4
- `charging_bonus`: 0.2 at origin/dest, 0.1 if near charging node (`"yes"` or `"near"`), 0 otherwise

### Sustainability (CO₂)

```
co2_saved_kg = (distance_miles × weight_tons × 161.8) / 1000
```

GLEC Standard: 161.8 g CO₂/ton-mile for average freight truck.

### Priority thresholds

| Priority | Condition |
|---|---|
| HIGH | final_score > 25 |
| MEDIUM | 10–25 |
| LOW | < 10 |
| INCOMPATIBLE | compatible = false (score forced to 0) |

### Severity gates

- `compatible = false` → score 0, priority INCOMPATIBLE
- `route_match < 0.4` → feasibility 0

## Einride Smartcharger Stations

7 confirmed stations used for charging proximity scoring (`scrape.py: CHARGING_NODES`):

| Station | Lat | Lon | Type |
|---|---|---|---|
| Rosersberg | 59.833 | 17.897 | full |
| Eskilstuna | 59.366 | 16.502 | full |
| Norrköping | 58.570 | 16.150 | full |
| Varberg | 57.106 | 12.251 | full |
| Borås | 57.721 | 12.940 | small |
| Ljungby | 56.833 | 13.933 | small |
| Markaryd | 56.461 | 13.594 | small |

Classification (`classify_charging_node`): `"yes"` if ≤20 km from full station, `"near"` if ≤20 km from small station, `"no"` otherwise.

## Key Domain Constants

- **Base route:** Stockholm (18.065, 59.333) → Gothenburg (11.970, 57.706), ~471 km, ~342 min
- **Detour budget:** 30 min for scoring (route_match drops to 0), 60 min hard filter in pipeline
- **Corridor nodes:** Gothenburg → Alingsås → Jönköping → Linköping → Norrköping → Eskilstuna → Stockholm
- **Bbox:** `56.0,12.5,59.5,18.5` (south, west, north, east — excludes Denmark)
- **SNI 46** = wholesale (high freight) vs **SNI 47** = retail (exclude)
- **Incompatible cargo types:** food (cold chain), pharma (temp-sensitive), hazmat

## External APIs

| API | URL | Auth | Rate limit |
|---|---|---|---|
| OSM Overpass | `https://overpass-api.de/api/interpreter` | None | Be respectful |
| ABPI.se | `https://abpi.se/api` | OAuth token (env: `ABPI_TOKEN`, `ABPI_EMAIL`, `ABPI_CLIENT_NAME`) | Paid, retry on 429 |
| OSRM routing | `http://router.project-osrm.org/route/v1/driving/...` | None | Be respectful, 1 req/sec |
| Nominatim | `https://nominatim.openstreetmap.org/search` | None | 1 req/sec |

ABPI auth: reads `.env` file at repo root for `ABPI_TOKEN`, `ABPI_EMAIL`, `ABPI_CLIENT_NAME`. Exchanges API key for Bearer token via `POST /api/oauth/token`.

## SNI Weight Reference

| SNI | Industry | Weight |
|---|---|---|
| 52 | Warehousing & storage | 1.0 |
| 49 | Road freight / 3PLs | 1.0 |
| 29 | Motor vehicle mfg | 0.9 |
| 46 | Wholesale trade (DCs) | 0.85 |
| 28 | Industrial machinery | 0.75 |
| 10 | Food & beverage mfg | 0.60 |
| 20 | Chemical mfg | 0.55 |

## Known Einride Partners (seed candidates)

| Company | Location | Relationship |
|---|---|---|
| Oatly | Helsingborg | Electric truck customer |
| DB Schenker | Jönköping | First AET commercial deployment |
| Apotea | Morgongåva | Autonomous operations |
| Catena (Ingelsta) | Norrköping | Charging infrastructure partner |

The full seed list (~25 companies) is in `scrape.py: SEED_COMPANIES`, including Volvo, Scania, IKEA, DHL, PostNord, SKF, and port/terminal operators.

## Data Columns

### `candidates_raw.csv` (pipeline output)

`company_name`, `org_number`, `address`, `city`, `postcode`, `lat`, `lon`, `sni_code`, `sni_activity`, `sni_weight`, `facility_type`, `facility_area_m2`, `detour_min`, `freight_type`, `compatible`, `revenue_sek`, `turnover_band`, `employee_count`, `number_of_vehicles`, `volume_score`, `source`, `reliability`

### `backhaul_candidates.csv` (scoring input)

`company`, `city`, `lat`, `lon`, `sni_code`, `facility_type`, `facility_area_m2`, `detour_min`, `freight_type`, `compatible`, `volume_weight`, `charging_node`, `score`
