# Zero Empty Miles — Technical Approach

## The Problem

- Every Einride truck completing a Gothenburg→Stockholm delivery drives **471 km back empty**
- Wasted energy, wasted capacity, unnecessary CO2

## Our Solution

- An automated pipeline that **discovers, scores, and ranks backhaul opportunities** along the return corridor
- Turns empty miles into revenue miles

---

## Data Pipeline

- **Facility discovery** — query OSM Overpass for all warehouse, industrial, and manufacturing buildings in the corridor bounding box (56.0°N–59.5°N, 12.5°E–18.5°E)
- **Company enrichment** — match discovered facilities to the Swedish business registry (ABPI.se) to get SNI industry codes, revenue, employee counts, and fleet sizes
- **Geocoding** — fill missing city names via Nominatim reverse geocoding
- **Detour calculation** — compute driving-time detour for each candidate vs. the base route using OSRM, run in parallel (5 workers)
- **Partner seeding** — merge 25 known Einride partners (DB Schenker, Apotea, Volvo, IKEA, etc.) so confirmed relationships always surface
- **Deduplication** — remove duplicates by exact name+city match and proximity merge (200m + shared name prefix)
- **Filtering** — drop candidates with no coordinates, detour > 60 min, retail SNI codes, or generic/unnamed facilities

---

## Scoring Engine

- **Final score:** `(demand × feasibility) + (CO2 saved / 5)`
- **Demand score:** facility area (structural scale) + weighted demand signals (reliability, recency, specificity)
- **Feasibility:** route match (drops to 0 at 30 min detour) × 0.6 + capacity fit × 0.2 + charging proximity bonus
- **CO2 savings:** GLEC Framework standard — 161.8 g CO2/ton-mile for average freight truck
- **Priority classification:** HIGH (>25), MEDIUM (10–25), LOW (<10), INCOMPATIBLE (score 0)

### Severity gates

- Incompatible cargo (food/cold chain, pharma, hazmat) → score forced to 0
- Route match < 0.4 (detour > 18 min) → feasibility zeroed
- Detour > 60 min → dropped from pipeline entirely

---

## Einride-Specific Intelligence

- **Charging station awareness** — all 7 Einride Smartcharger stations (Rosersberg, Eskilstuna, Norrköping, Varberg, Borås, Ljungby, Markaryd) integrated into feasibility scoring; candidates within 20 km of a charger get a bonus
- **SNI-based cargo compatibility** — Swedish industry codes automatically classify freight type and flag incompatible cargo for Einride's current fleet
- **Known partner seeding** — 25 confirmed partners pre-loaded so existing relationships are ranked alongside new discoveries

---

## Tech Stack

- **Python 3.13** — fast prototyping, rich geo/data ecosystem
- **UV** — deterministic, fast dependency management
- **OSM Overpass API** — open data for every warehouse/factory in Sweden
- **ABPI.se API** — Swedish business registry (SNI codes, financials, fleet size); OAuth token auth
- **Nominatim** — reverse geocoding for missing city names
- **OSRM** — open-source driving-time routing, no API key needed
- **Leaflet.js** — interactive scored map output, zero build step
- **GLEC Framework** — industry-standard freight CO2 emission factors

---

## What's Next

- **Live demand signals** — integrate freight marketplace data for real-time volume
- **Multi-route expansion** — apply the same pipeline to any Einride corridor
- **Fleet scheduling** — connect scores to Einride's route planner for automated dispatch
- **Temporal patterns** — weight candidates by day-of-week and seasonal freight cycles
