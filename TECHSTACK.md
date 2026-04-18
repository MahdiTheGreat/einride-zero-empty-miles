# Zero Empty Miles — Technical Approach

## The Problem

- Every Einride truck completing a Gothenburg->Stockholm delivery drives **471 km back empty**
- Wasted energy, wasted capacity, unnecessary CO2

## Our Solution

- A full-stack platform that **discovers, scores, ranks, and prices backhaul opportunities** along the return corridor
- Interactive map + sales tool with per-candidate revenue estimates and one-click outreach
- Turns empty miles into revenue miles

---

## Data Pipeline

- **Facility discovery** — query OSM Overpass for all warehouse, industrial, and manufacturing buildings in the corridor bounding box (56.0-59.5°N, 12.5-18.5°E)
- **Company enrichment** — match discovered facilities to the Swedish business registry (ABPI.se) to get SNI industry codes, revenue, employee counts, and fleet sizes
- **Geocoding** — fill missing city names via Nominatim reverse geocoding
- **Detour calculation** — compute driving-time detour for each candidate vs. the base route using OSRM, run in parallel (5 workers)
- **Partner seeding** — merge 23 known Einride partners (DB Schenker, Apotea, Volvo, IKEA, etc.) with enriched facility data (area, employees, revenue, addresses) so confirmed relationships always surface
- **Deduplication** — remove duplicates by exact name+city match and proximity merge (200m + shared name prefix)
- **Filtering** — drop candidates with no coordinates, detour > 60 min, retail SNI codes, or generic/unnamed facilities
- **Volume scoring** — compute volume proxy from facility area (60%) and employee count (40%)

---

## Scoring Engine

Three-pillar model combining reliability, feasibility, and sustainability:

```
CoreScore  = 0.40 x Reliability + 0.35 x Feasibility + 0.25 x Sustainability
RawScore   = CoreScore x 100 x SNI_Weight
FinalScore = min-max normalized across all candidates (0-100)
```

- **Reliability:** `0.7 x min(1, closed_deals/10) + 0.3 x min(1, area_m2/50000)` — tracks deal history and facility scale
- **Feasibility:** `route_match x 0.6 + capacity_fit x 0.2 + charging_bonus` — route match drops to 0 at 60 min detour; charging bonus for proximity to Einride Smartcharger stations
- **Sustainability:** `min(1, co2_saved_kg/20)` — CO2 savings via GLEC Framework (139.0 g CO2e/ton-mile WTW)
- **Priority classification:** HIGH (>=70), MEDIUM (40-69), LOW (<40), INCOMPATIBLE (score 0)

### Revenue Estimation

Per-shipment lane pricing based on **actual pickup-to-destination distance** (not full corridor):

```
Lane_Price = Cost_per_km x Pickup_to_Dest_km x Volume_Factor x Frequency_Factor + Detour_Cost
```

- Cost range: 1.2-2.5 EUR/km (mid: 1.85 EUR/km) for electric truck corridor
- Pickup distance: haversine x 1.3 road factor from candidate to Gothenburg
- Volume/frequency tiers derived from SNI code, facility area, and employee count

### Severity gates

- Incompatible cargo (food/cold chain, pharma, hazmat) -> score forced to 0
- Route match < 0.4 (detour > 36 min) -> feasibility zeroed
- Detour > 60 min -> dropped from pipeline entirely

---

## Einride-Specific Intelligence

- **Charging station awareness** — all 7 Einride Smartcharger stations (Rosersberg, Eskilstuna, Norrkoping, Varberg, Boras, Ljungby, Markaryd) integrated into feasibility scoring; candidates within 20 km of a charger get a bonus
- **SNI-based cargo compatibility** — Swedish industry codes automatically classify freight type and flag incompatible cargo for Einride's current fleet
- **Known partner seeding** — 23 confirmed partners pre-loaded with enriched facility data so existing relationships are ranked alongside new discoveries

---

## Full-Stack Architecture

### Backend (Python + FastAPI)

- **FastAPI** with Pydantic v2 schemas — 9 REST endpoints for search, company detail, outreach, saved items, and recent searches
- **BackhaulRanker** (`src/rank_metrics.py`) — three-pillar scoring model
- **Revenue estimator** (`src/revenue_estimator.py`) — location-aware lane pricing
- **Outreach generator** (`app/services/outreach.py`) — template-based email generation in EN/SV with 3 tone options
- **OSRM integration** — live route polylines and detour calculations

### Frontend (React + TypeScript)

- **React 19** with TanStack Router — SPA with search form + results split view
- **Leaflet corridor map** — color-coded detour routes, revenue labels on markers, interactive popups
- **Expandable company cards** — fit score, score breakdown, revenue estimate, CO2 savings, outreach generation
- **Collapsible filters** — industry, sustainability, location, min fit score (default 50)

---

## Tech Stack

| Layer | Technology |
|---|---|
| Backend API | Python 3.13, FastAPI, Pydantic v2 |
| Package management | UV (deterministic, fast) |
| Frontend | React 19, TypeScript, TanStack Router, Tailwind CSS v4 |
| Map | Leaflet + react-leaflet, CARTO tiles |
| Data discovery | OSM Overpass API |
| Business enrichment | ABPI.se API (OAuth token auth) |
| Geocoding | Nominatim |
| Routing | OSRM (open-source driving-time routing) |
| CO2 methodology | GLEC Framework v3.1 (WTW) |
| Testing | pytest |

---

## What's Next

- **Live demand signals** — integrate freight marketplace data for real-time volume
- **Multi-route expansion** — apply the same pipeline to any Einride corridor
- **Fleet scheduling** — connect scores to Einride's route planner for automated dispatch
- **LLM-powered outreach** — replace templates with AI-generated personalized emails
- **Temporal patterns** — weight candidates by day-of-week and seasonal freight cycles
