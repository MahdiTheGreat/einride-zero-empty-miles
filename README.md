# Zero Empty Miles — Backhaul Copilot

link to video demo of the fully-functioning prototype: https://drive.google.com/file/d/1IDXESm2vOQAzruXRkkDMlWCzC7bDxfQ-/view?usp=sharing

## Executive Summary

Every Einride electric truck completing a Gothenburg-to-Stockholm delivery drives **471 km back empty** — wasting energy, capacity, and generating unnecessary emissions. **Zero Empty Miles** is a full-stack platform that automatically discovers, scores, and ranks backhaul opportunities along the return corridor, turning empty miles into revenue miles.

The system combines **open geospatial data** (OpenStreetMap), **Swedish business registry enrichment** (ABPI.se), and a **three-pillar scoring engine** (reliability, feasibility, sustainability) to evaluate 430+ candidate companies along the E20 corridor. A sales team can search for backhaul opportunities, view color-coded detour routes on an interactive map, see estimated per-shipment revenue for each candidate, and generate personalized outreach emails — all from a single interface.

### Key Metrics

- **434 candidate companies** identified and scored along the corridor
- **23 seed partners** pre-loaded (DB Schenker, Volvo, IKEA, PostNord, etc.)
- **7 Einride Smartcharger stations** integrated into feasibility scoring
- **Per-shipment revenue estimates** based on actual pickup-to-destination distance
- **CO2 savings** calculated per GLEC Framework standards (139 g CO2e/ton-mile WTW)

### How It Works

1. **Discover** — Query OSM Overpass for warehouses, factories, and logistics hubs in the corridor bounding box (56.0-59.5°N, 12.5-18.5°E)
2. **Enrich** — Match facilities to the Swedish business registry for SNI codes, revenue, employee counts, and fleet sizes
3. **Score** — Rank each candidate on reliability (deal history + facility scale), feasibility (detour + capacity + charging proximity), and sustainability (estimated CO2 avoided)
4. **Price** — Estimate per-shipment lane revenue based on haul distance from pickup to Gothenburg, adjusted for volume and frequency tiers
5. **Present** — Interactive map with color-coded detour routes, revenue labels, fit scores, and one-click outreach email generation

---

## Architecture

```
app/                          — FastAPI backend (API + scoring + outreach)
  main.py                     — API endpoints (search, companies, outreach, saved, recent)
  schemas.py                  — Pydantic v2 models
  services/
    search.py                 — Candidate loading, scoring, OSRM routing
    outreach.py               — Template-based outreach email generation (EN/SV)
    storage.py                — In-memory saved companies + recent searches

src/                          — Data pipeline + scoring engine
  scrape.py                   — Discovery pipeline: OSM → ABPI → Nominatim → OSRM → CSV
  rank_metrics.py             — BackhaulRanker: three-pillar scoring model
  revenue_estimator.py        — Lane pricing: pickup-to-destination cost model
  generate_scored_map.py      — Standalone scored map generator (Leaflet HTML)
  postprocess.py              — CSV postprocessing utilities

backhaul-navigator-0e9b3d7c-main/  — React frontend (TanStack Router + Leaflet)
  src/components/
    CorridorMap.tsx            — Interactive corridor map with color-coded routes
    CompanyCardExpandable.tsx  — Expandable company cards with score breakdowns
    CompanyDetail.tsx          — Full company detail view
  src/routes/
    index.tsx                  — Search form
    results.tsx                — Results page (list + map split view)

data/
  candidates_raw.csv           — Full pipeline output (434 rows, all enriched fields)
  backhaul_candidates.csv      — Scoring input subset
```

### Pipeline Flow (`uv run python src/scrape.py`)

1. Query OSM Overpass API for warehouse/industrial/manufacture buildings in bbox
2. Fill missing cities via Nominatim reverse geocoding
3. Enrich with ABPI.se company data (SNI codes, addresses, financials) — parallel, OAuth token auth
4. Merge 23 seed candidates (known partners)
5. Compute detour minutes via OSRM routing API (parallel, 5 workers)
6. Deduplicate by proximity (haversine) and name
7. Filter: drop no-lat/lon, detour > 60 min, generic/unnamed, retail SNI
8. Compute volume scores (area 60% + employee count 40%)
9. Output: `data/candidates_raw.csv` + `debug_map.html`

CLI flags: `--dry-run`, `--test` (10 known companies only), `--no-cache`

---

## Scoring Engine

Three-pillar model implemented in `src/rank_metrics.py`:

```
CoreScore = 0.40 x Reliability + 0.35 x Feasibility + 0.25 x Sustainability
RawScore  = CoreScore x 100 x SNI_Weight
FinalScore = min-max normalized across all candidates (0-100)
```

| Pillar | Components | Weight |
|---|---|---|
| **Reliability** | Deal history (70%) + facility scale (30%) | 40% |
| **Feasibility** | Route match (60%) + capacity fit (20%) + charging bonus | 35% |
| **Sustainability** | CO2 savings (GLEC: 139 g CO2e/ton-mile WTW) | 25% |

**Priority tiers:** HIGH (>=70), MEDIUM (40-69), LOW (<40), INCOMPATIBLE (score 0)

**Severity gates:**
- Incompatible cargo (food/cold chain, pharma, hazmat) -> score forced to 0
- Route match < 0.4 (detour > 36 min) -> feasibility zeroed
- Detour > 60 min -> dropped from pipeline entirely

---

## Revenue Estimation

Per-shipment lane pricing in `src/revenue_estimator.py`:

```
Lane_Price = (Cost_per_km x Pickup_to_Dest_km x Volume_Factor x Frequency_Factor) + Detour_Cost
```

- **Cost per km:** 1.85 EUR/km (midpoint of 1.2-2.5 EUR/km range for electric truck corridor)
- **Pickup distance:** Haversine x 1.3 road factor from candidate location to Gothenburg
- **Volume tiers:** high (0.90x discount), normal (1.0x), low (1.15x premium)
- **Frequency tiers:** daily (0.85x), frequent (0.92x), regular (1.0x), occasional (1.10x)

Example revenue by pickup location:
| Pickup | Haul km | Est. revenue |
|---|---|---|
| Stockholm | ~516 km | ~EUR 955 |
| Norrkoping | ~342 km | ~EUR 633 |
| Jonkoping | ~169 km | ~EUR 312 |

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend | Python 3.13, FastAPI, Pydantic v2, UV |
| Frontend | React 19, TypeScript, TanStack Router, Tailwind CSS, Leaflet |
| Data pipeline | OSM Overpass, ABPI.se (OAuth), Nominatim, OSRM |
| Scoring | GLEC Framework (CO2), Swedish SNI codes |
| Testing | pytest |

---

## Development

```bash
# Install dependencies
uv sync

# Run API server
uv run uvicorn app.main:app --reload

# Run frontend
cd backhaul-navigator-0e9b3d7c-main && npm run dev

# Run data pipeline
uv run python src/scrape.py

# Run tests
uv run pytest

# Lint + format
uv run ruff check . && uv run ruff format .
```

---

## External APIs

| API | Purpose | Auth |
|---|---|---|
| OSM Overpass | Facility discovery | None |
| ABPI.se | Swedish business registry | OAuth token (`.env`) |
| OSRM | Driving-time routing | None |
| Nominatim | Reverse geocoding | None |

---

## What's Next

- **Live demand signals** — integrate freight marketplace data for real-time volume
- **Multi-route expansion** — apply the pipeline to any Einride corridor
- **Fleet scheduling** — connect scores to Einride's route planner for automated dispatch
- **LLM-powered outreach** — replace templates with AI-generated personalized emails
- **Temporal patterns** — weight candidates by day-of-week and seasonal freight cycles
