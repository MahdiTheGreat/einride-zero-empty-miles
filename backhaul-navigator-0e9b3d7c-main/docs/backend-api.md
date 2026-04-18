# Backhaul Copilot — Backend API Spec

FastAPI contract for the Backhaul Copilot frontend. This document is the
single source of truth for endpoint shapes and Pydantic models.

- Base URL: configured via `VITE_API_BASE_URL` (frontend) and served by FastAPI.
- Content type: `application/json` for all requests/responses.
- Casing: **snake_case** on the wire. The frontend maps to camelCase in `src/lib/api.ts`.
- Auth: none for v1 (internal tool).
- Errors: `{ "error": { "code": "string", "message": "string", "details": {} } }` with a non-2xx HTTP status.
- CORS: allow Lovable preview + published origins + localhost, methods `GET, POST, DELETE, OPTIONS`.

---

## 1. Endpoint summary

| Method | Path                              | Purpose                                  |
|--------|-----------------------------------|------------------------------------------|
| POST   | `/api/search`                     | Rank backhaul candidates for a route     |
| GET    | `/api/companies/{company_id}`     | Single company detail                    |
| POST   | `/api/outreach/generate`          | Generate an outreach email draft         |
| GET    | `/api/saved`                      | List saved companies + drafts            |
| POST   | `/api/saved`                      | Save a company (optionally with draft)   |
| DELETE | `/api/saved/{company_id}`         | Unsave a company                         |
| GET    | `/api/recent-searches`            | List recent searches                     |
| POST   | `/api/recent-searches`            | Push a recent search                     |
| GET    | `/api/health`                     | Liveness probe                           |

---

## 2. Key types

### 2.1 RankResult

```json
{
  "final_score": 71.86,
  "feasibility": 0.66,
  "demand_points": 0.51,
  "co2_saved_kg": 23.4,
  "priority": "HIGH"
}
```

Priority: `HIGH` (>=70), `MEDIUM` (40-69), `LOW` (<40), `INCOMPATIBLE`.

### 2.2 LanePricing

```json
{
  "lane_price_eur": 690.33,
  "base_price_eur": 655.0,
  "volume_tier": "high",
  "volume_factor": 0.90,
  "frequency_tier": "daily",
  "frequency_factor": 0.85,
  "detour_cost_eur": 25.16,
  "cost_per_km_eur": 1.85
}
```

Revenue is based on **pickup-to-destination (Gothenburg) distance**, not the full corridor. `base_price_eur` = `cost_per_km_eur` x haul distance in km.

### 2.3 Candidate

```json
{
  "id": "volvo-cars-torslanda",
  "name": "Volvo Cars Torslanda",
  "industry": "Automotive Manufacturing",
  "city": "Gothenburg",
  "address": "Volvo Torslandaverken",
  "coords": { "lat": 57.72, "lng": 11.97 },
  "area_m2": 370000,
  "rank": { "final_score": 71.86, "feasibility": 0.66, "demand_points": 0.51, "co2_saved_kg": 23.4, "priority": "HIGH" },
  "fit_score": 83,
  "lane_pricing": { "lane_price_eur": 690.33, "..." : "..." },
  "detour": { "polyline": [...], "detour_miles": 8.4, "detour_min": 13.6, "route_match_score": 0.55 },
  "inputs": { "weight_tons": 20.0, "capacity_fit": 1.0, "charging_node": "no", "compatible": true, "signals": [] },
  "reasons": ["Only 14 min detour from main route", "High sustainability impact: 23 kg CO2 saved per trip"],
  "contact": null,
  "facility_type": "manufacture",
  "freight_type": "dry_van",
  "sni_code": "29.10",
  "sni_activity": "Manufacture of motor vehicles",
  "source": "seed"
}
```

Note: The frontend uses `Math.round(rank.final_score)` as the display score (the green circle). The `fit_score` field exists on the API response but is not used by the current frontend.

---

## 3. Endpoints

### 3.1 `POST /api/search`

**Request**

```json
{
  "from": "Gothenburg",
  "to": "Stockholm",
  "date": "2026-04-19",
  "truck_type": "Electric — Class 8",
  "capacity": "33 pallets"
}
```

**Response 200**: `{ "search_id": "uuid", "route": Route, "candidates": [Candidate, ...] }`

Sorted by `fit_score` desc, then `final_score` desc, then `name` asc. Currently returns ~434 candidates. The frontend defaults to showing only those with score >= 50.

### 3.2 `GET /api/companies/{company_id}`

Company IDs are ASCII slugs with Swedish characters transliterated (e.g. `saab-linkoping`, `ikea-dc-eskilstuna`).

**Response 200**: `Candidate` object.
**Response 404**: `{ "detail": { "error": { "code": "not_found", "message": "..." } } }`

### 3.3 `POST /api/outreach/generate`

**Request**

```json
{
  "company_id": "volvo-cars-torslanda",
  "tone": "Professional",
  "lang": "EN"
}
```

- `tone`: `Professional | Concise | Sustainability-led`
- `lang`: `EN | SV`

**Response 200**: `{ "subject": "...", "body": "..." }`

Template-based generation. Body includes company name, city, detour minutes, CO2 savings, and feasibility score.

### 3.4 `GET /api/saved`

```json
{ "items": [{ "company": Candidate, "saved_at": "2026-04-18T10:12:00Z", "draft": null }] }
```

### 3.5 `POST /api/saved`

```json
{ "company_id": "volvo-cars-torslanda", "draft": null }
```

### 3.6 `DELETE /api/saved/{company_id}`

**Response 200**: `{ "saved": false }`

### 3.7 `GET /api/recent-searches`

```json
{ "items": [{ "from": "Gothenburg", "to": "Stockholm", "date": "2026-04-19", "truck_type": "...", "capacity": "...", "ts": "..." }] }
```

### 3.8 `POST /api/recent-searches`

Body: same shape as one item (without `ts`). Server stamps `ts`.

### 3.9 `GET /api/health`

```json
{ "status": "ok", "version": "1.0.0" }
```

---

## 4. Implementation notes

- **Scoring**: `rank_metrics.py` `BackhaulRanker.score_lead()` produces raw scores. For batch ranking, `rank_leads()` normalizes to 0-100. Single-candidate API lookups use raw scores directly with thresholds at 70/40.
- **Revenue**: `revenue_estimator.py` computes lane price based on haversine distance from candidate to Gothenburg x 1.3 road factor, not the full corridor length.
- **Slug IDs**: Swedish characters are transliterated to ASCII (`a, a, o, u`). Example: `Jonkoping` -> `jonkoping`, `Norrkoping` -> `norrkoping`.
- **Polylines**: served as `[lat, lng]` arrays (not GeoJSON `[lng, lat]`) to match Leaflet.
- **Weight fallback**: When `volume_score` is 0 (common for seed candidates), `weight_tons` falls back to area-based estimation: `max(4, min(24, area/4000)) x max(0.4, sni_weight)`.
- **Sort**: candidates by `fit_score` desc, then `final_score` desc, then `name` asc.
- **Caching**: candidate CSV is loaded once and cached in memory. Restart server to reload.
- **Storage**: saved items and recent searches are in-memory (lost on restart). Replace with database for production.
