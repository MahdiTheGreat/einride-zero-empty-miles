# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Hackathon project: static backhaul opportunity identification and scoring system for Einride's electric truck route between Gothenburg and Stockholm (~470 km via E20). Identifies candidate companies along the return corridor (Stockholm → Gothenburg) whose pickup location falls within a 30-minute detour budget, scores them, and outputs a ranked list.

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
  data.py           — Data loading, API clients (Overpass, ABPI, OSRM, Nominatim), geocoding
  rank_metrics.py   — Scoring model, filtering logic, ranking pipeline
data/
  backhaul_candidates.csv — Sample candidate dataset (partially synthetic, see below)
```

**Pipeline flow:**
1. Query OSM Overpass API for warehouse/industrial facilities along E20 corridor
2. Query ABPI.se for Swedish company data (SNI codes, addresses)
3. Geocode addresses via Nominatim
4. Join OSM facilities with company data by proximity/name
5. Filter by SNI code and cargo compatibility (dry van only)
6. Compute detour minutes via OSRM routing API
7. Filter candidates with detour > 30 min
8. Score and rank remaining candidates
9. Output: CSV + Leaflet map

## Scoring Model

```
score = compatible × volume_weight × sni_weight × area_normalized × charging_multiplier × (1 / (1 + detour_min / 30))
```

- `compatible`: binary, 1 if dry-van compatible (excludes food/pharma/hazmat)
- `volume_weight`: freight volume likelihood 0–1 (manual prior on company size)
- `sni_weight`: industry freight density 0–1 (keyed on SNI division)
- `area_normalized`: facility area / 120,000 m², capped at 1.0
- `charging_multiplier`: 1.0 near charging nodes, 0.9 within 20 km, 0.7 otherwise
- `detour_min`: extra minutes added to base route by pickup (from OSRM)

## Key Domain Constants

- **Base route:** Gothenburg port (11.970, 57.706) → Stockholm (18.065, 59.333)
- **Detour budget:** 30 minutes max
- **Corridor nodes:** Gothenburg → Alingsås → Jönköping → Linköping → Norrköping → Eskilstuna → Stockholm
- **SNI 46** = wholesale (high freight, use this) vs **SNI 47** = retail (low freight, exclude)
- **Incompatible cargo types:** food (cold chain), pharma (temp-sensitive), hazmat

## External APIs (all free, no keys required)

| API | URL | Rate limit |
|---|---|---|
| OSM Overpass | `https://overpass-api.de/api/interpreter` | Be respectful |
| ABPI.se | `https://abpi.se` | 100 calls/day |
| SCB open data | `https://www.scb.se/en/services/open-data-api/` | None |
| OSRM routing | `http://router.project-osrm.org/route/v1/driving/...` | Be respectful |
| Nominatim | `https://nominatim.openstreetmap.org/search` | 1 req/sec |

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

## Known Einride Partners (highest priority candidates)

| Company | Location | Relationship |
|---|---|---|
| Oatly | Helsingborg | Electric truck customer |
| DB Schenker | Jönköping | First AET commercial deployment |
| Apotea | Morgongåva | Autonomous operations |
| Catena (Ingelsta) | Norrköping | Charging infrastructure partner |

## Synthetic Data Warning

These fields in `data/backhaul_candidates.csv` are placeholder values that must be replaced with real API data: `facility_area_m2`, `detour_min`, `lat`/`lon`, `volume_weight`. Several company locations are approximate city centres.
