# Frontend Data Guide — Backhaul Copilot

This folder contains reference data for the scored map UI. The full application is now a React + FastAPI stack with an interactive corridor map.

## Context

An Einride electric truck drives **Gothenburg -> Stockholm** with cargo. The return leg (**Stockholm -> Gothenburg**) is currently empty. We identify companies along the return corridor whose freight we could pick up as a backhaul, score them, and visualise the opportunities on an interactive map with revenue estimates.

**Base route:** Stockholm (59.333, 18.065) -> Gothenburg (57.706, 11.970), ~470 km, ~342 min via E20.

**Detour budget:** max 60 min hard filter in pipeline, scoring drops to 0 feasibility at 36 min.

---

## Data Model 1: Raw Candidate (`candidates_raw.csv`)

Each row is a company facility that _might_ be a backhaul pickup point. Two data sources:

- **`source: "osm"`** — discovered via OpenStreetMap Overpass API, enriched with ABPI.se company data
- **`source: "seed"`** — 23 manually curated known partners with enriched facility data (area, employees, revenue, addresses)

### Column reference

| Column | Type | Description |
|---|---|---|
| `company_name` | string | Company or facility name |
| `org_number` | string | Swedish org number |
| `address` | string | Street address |
| `city` | string | City name |
| `postcode` | string | Postal code |
| `lat` | float | Latitude (WGS84) |
| `lon` | float | Longitude (WGS84) |
| `sni_code` | string | Swedish SNI code (= EU NACE), e.g. `"52.10"`. Determines industry |
| `sni_activity` | string | Human-readable industry description |
| `sni_weight` | float 0-1 | How freight-dense this industry is (1.0 = warehousing, 0.4 = pharma) |
| `facility_type` | enum | `warehouse`, `3pl`, `manufacture`, `unknown` |
| `facility_area_m2` | float | Facility footprint in m2 |
| `detour_min` | float | Extra minutes added to base route if we stop here (from OSRM) |
| `freight_type` | enum | `dry_van`, `food`, `pharma`, `hazmat`, `unknown` |
| `compatible` | bool | `True` if cargo type fits our truck (excludes food/pharma/hazmat) |
| `revenue_sek` | float | Company revenue in TSEK |
| `turnover_band` | string | Revenue band classification |
| `employee_count` | int | Employee count at company/facility |
| `number_of_vehicles` | int | Registered vehicles |
| `volume_score` | float 0-1 | Volume proxy: `0.4 x (emp/5000) + 0.6 x (area/120000)` |
| `source` | enum | `osm` or `seed` |
| `closed_deals` | int | Number of past deals (0 for most OSM-sourced, higher for seeds) |

---

## Data Model 2: Scored Output (API response)

After scoring, each candidate gets these computed fields via the `/api/search` endpoint:

| Field | Type | Description |
|---|---|---|
| `rank.final_score` | float | Composite ranking score (0-100 after normalization) |
| `rank.priority` | enum | `HIGH` (>=70), `MEDIUM` (40-69), `LOW` (<40), `INCOMPATIBLE` (score=0) |
| `rank.feasibility` | float 0-1 | Route feasibility |
| `rank.demand_points` | float | Reliability score |
| `rank.co2_saved_kg` | float | Estimated CO2 saved (GLEC: 139 g CO2e/ton-mile WTW) |
| `lane_pricing.lane_price_eur` | float | Estimated per-shipment revenue (EUR) based on pickup-to-Gothenburg distance |
| `lane_pricing.base_price_eur` | float | Base price before volume/frequency adjustments |
| `lane_pricing.volume_tier` | string | `high`, `normal`, `low` |
| `lane_pricing.frequency_tier` | string | `daily`, `frequent`, `regular`, `occasional` |
| `lane_pricing.detour_cost_eur` | float | Additional cost from detour |
| `detour.detour_min` | float | Actual added delay in minutes from OSRM |
| `detour.route_match_score` | float 0-1 | `max(0, 1 - detour_min/30)` |

### Scoring formula

```
CoreScore = 0.40 x Reliability + 0.35 x Feasibility + 0.25 x Sustainability
RawScore  = CoreScore x 100 x SNI_Weight
FinalScore = min-max normalized (0-100)
```

### Revenue formula

```
Lane_Price = Cost_per_km x Pickup_to_Dest_km x Volume_Factor x Frequency_Factor + Detour_Cost
```

Revenue is based on the **actual haul distance from the candidate's pickup location to Gothenburg**, not the full corridor length. Stockholm-area candidates generate ~EUR 955/shipment; Jonkoping-area ~EUR 312.

---

## SNI Weight Reference

| SNI code | Industry | Weight |
|---|---|---|
| 52 | Warehousing & storage | 1.0 |
| 49 | Road freight / 3PLs | 1.0 |
| 29 | Motor vehicle mfg | 0.9 |
| 46 | Wholesale trade (DCs) | 0.85 |
| 28 | Industrial machinery | 0.75 |
| 11 | Beverages | 0.65 |
| 10 | Food & beverage mfg | 0.60 |
| 21 | Pharmaceuticals | 0.40 |
| 20 | Chemical mfg | 0.30 |

---

## External APIs

| API | Purpose | Auth |
|---|---|---|
| OSRM | Route geometry + drive times | None (`router.project-osrm.org`) |
| CARTO | Map tiles (dark + light themes) | None |
| OSM Overpass | Facility discovery (pipeline) | None |
| ABPI.se | Swedish company data (pipeline) | OAuth token |
