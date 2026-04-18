# Frontend Data Guide — Backhaul Scored Map

This folder contains everything you need to understand and redesign the scored map UI. The map visualises the top backhaul (return-leg) pickup opportunities along Einride's Stockholm → Gothenburg electric truck corridor.

## Files in this folder

| File | Description |
|---|---|
| `scored_map.html` | Working prototype — open in a browser to see the current state |
| `candidates_sample.csv` | 10-row sample of the raw candidate data (full set has ~30 rows) |
| `DATA_GUIDE.md` | This file |

---

## Context

An Einride electric truck drives **Gothenburg → Stockholm** with cargo. The return leg (**Stockholm → Gothenburg**) is currently empty. We identify companies along the return corridor whose freight we could pick up as a backhaul, score them, and visualise the top options on a map.

**Base route:** Stockholm (59.333, 18.065) → Gothenburg (57.706, 11.970), ~470 km, ~342 min via E20.

**Detour budget:** max 30 minutes added to the base route.

---

## Data Model 1: Raw Candidate (`candidates_sample.csv`)

Each row is a company facility that _might_ be a backhaul pickup point. Two data sources:

- **`source: "osm"`** — discovered via OpenStreetMap Overpass API, enriched with ABPI.se company data
- **`source: "seed"`** — manually curated known partners / high-value targets

### Column reference

| Column | Type | Description |
|---|---|---|
| `company_name` | string | Company or facility name |
| `org_number` | string | Swedish org number (may be blank for seeds) |
| `address` | string | Street address (blank if only geocoded) |
| `city` | string | City name |
| `postcode` | string | Postal code (blank for seeds) |
| `lat` | float | Latitude (WGS84) |
| `lon` | float | Longitude (WGS84) |
| `sni_code` | string | Swedish SNI code (= EU NACE), e.g. `"52.10"`. Determines industry |
| `sni_activity` | string | Human-readable industry description |
| `sni_weight` | float 0–1 | How freight-dense this industry is (1.0 = warehousing, 0.4 = pharma) |
| `facility_type` | enum | `warehouse`, `3pl`, `manufacture`, `unknown` |
| `facility_area_m2` | float | Facility footprint in m² (0 = unknown, needs API enrichment) |
| `detour_min` | float | Extra minutes added to base route if we stop here (from OSRM routing API) |
| `freight_type` | enum | `dry_van`, `food`, `pharma`, `hazmat`, `unknown` |
| `compatible` | bool | `True` if cargo type fits our truck (dry van only — excludes food/pharma/hazmat) |
| `source` | enum | `osm` or `seed` |

### Key filtering rules

- **Incompatible** (`compatible = False`): food (needs cold chain), pharma (temp-sensitive), hazmat. These should appear greyed out or excluded.
- **Detour > 30 min**: outside budget, deprioritised in scoring.
- **SNI weight** drives how likely a company is to have outbound freight. Warehousing/3PL (1.0) >> retail (0.5).

---

## Data Model 2: Scored Output (what the map renders)

After scoring, each candidate gets these computed fields. This is what the map popup currently shows:

| Field | Type | Description |
|---|---|---|
| `final_score` | float | Composite ranking score (higher = better opportunity). Range in practice: 0–120 |
| `priority` | enum | `HIGH` (>25), `MEDIUM` (10–25), `LOW` (<10), `INCOMPATIBLE` (score=0) |
| `feasibility` | float 0–1 | Route feasibility: combines route_match (detour penalty), capacity fit, and charging node bonus |
| `demand_points` | float | Demand signal strength (based on signals + facility area) |
| `co2_saved_kg` | float | Estimated CO₂ saved if this backhaul replaces an empty mile (GLEC standard: 161.8 g CO₂/ton-mile) |
| `route_match_score` | float 0–1 | How well the stop fits the route. `1.0` = no detour, `0.0` = 30+ min detour. Formula: `max(0, 1 - detour_min/30)` |
| `capacity_fit` | float 0–1 | Estimated volume/weight utilisation of truck capacity |
| `detour_added_min` | float | Actual added delay in minutes from OSRM routing (Stockholm → candidate → Gothenburg vs direct) |

### Scoring formula

```
final_score = (demand_score × feasibility) + (co2_saved_kg / 5)
```

Where:
- `demand_score = sum(signal_quality_scores) + (area_m2 / 1000)`
- `feasibility = (route_match × 0.6) + (capacity × 0.2) + charging_bonus`
  - `charging_bonus`: 0.2 if at origin/dest, 0.1 if near a charging node, 0 otherwise
  - Hard gate: feasibility = 0 if route_match < 0.4

### Priority thresholds

| Priority | Condition |
|---|---|
| `HIGH` | final_score > 25 |
| `MEDIUM` | final_score 10–25 |
| `LOW` | final_score < 10 |
| `INCOMPATIBLE` | compatible = false (score forced to 0) |

---

## Data Model 3: Route Geometry (embedded in scored_map.html)

The map embeds OSRM-fetched route polylines as JSON arrays of `[lat, lon]` coordinate pairs.

### `baseRoute`
Direct Stockholm → Gothenburg. Rendered as a dashed grey line. ~342 min, ~471 km.

### `detourRoutes`
Array of 5 objects, one per top candidate:

```json
{
  "coords": [[lat, lon], ...],   // Full route polyline: Stockholm → candidate → Gothenburg
  "added_min": 10.8,             // Extra minutes vs base route
  "rank": 1,
  "company": "Volvo Cars logistics"
}
```

Each detour route is drawn as a solid coloured line. A label at the route midpoint shows `+X min`.

---

## Visual Design (current prototype)

The `scored_map.html` prototype uses Leaflet + CARTO Voyager tiles. Current design choices:

- **Blobs** (filled circles) at each candidate location. Radius scales with `final_score` (15–45px range mapped linearly between min and max score in the top 5).
- **Colour palette** (one per candidate): `#16a34a`, `#22d3ee`, `#a855f7`, `#f97316`, `#ec4899`
- **Route lines** match blob colour, weight 4, opacity 0.7
- **Base route** is dashed grey (`#94a3b8`), weight 3, opacity 0.5
- **Delay labels** (`+X min`) are positioned at the midpoint of each detour route polyline
- **Popup** on blob click shows two sections: "Company Info" and "Score Components"
- **Legend** at bottom-right lists all 5 candidates with scores + base route

### Current top 5 results (for reference)

| Rank | Company | City | Score | Added delay |
|---|---|---|---|---|
| 1 | Volvo Cars logistics | Gothenburg | 120.0 | +10.8 min |
| 2 | Scania parts | Södertälje | 61.38 | +8.5 min |
| 3 | IKEA supply DC | Eskilstuna | 48.84 | +56.4 min |
| 4 | Catena / Ingelsta | Norrköping | 47.6 | +12.3 min |
| 5 | Elgiganten DC | Jönköping | 43.2 | +6.4 min |

---

## SNI Weight Reference

These weights determine how freight-dense an industry is (used in scoring):

| SNI code | Industry | Weight |
|---|---|---|
| 52 | Warehousing & storage | 1.0 |
| 49 | Road freight / 3PLs | 1.0 |
| 29 | Motor vehicle mfg | 0.9 |
| 46 | Wholesale trade (DCs) | 0.85 |
| 28 | Industrial machinery | 0.75 |
| 10 | Food & beverage mfg | 0.60 |
| 20 | Chemical mfg | 0.55 |

---

## External APIs used (all free, no keys)

| API | Purpose | Note |
|---|---|---|
| OSRM | Route geometry + drive times | `router.project-osrm.org` — be respectful with rate |
| CARTO Voyager | Map tiles | Works from local `file://` URLs (no referer needed) |
| OSM Overpass | Facility discovery | Used upstream in scraping, not in the map itself |
| ABPI.se | Swedish company data | Used upstream in scraping, not in the map itself |
