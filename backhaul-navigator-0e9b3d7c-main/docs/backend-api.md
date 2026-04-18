# Backhaul Copilot — Backend API Spec

FastAPI contract for the Backhaul Copilot frontend. This document is the
single source of truth for endpoint shapes, Pydantic models, and the
OpenAPI definition. Keep it in sync with the frontend (`src/lib/api.ts`)
and the FastAPI implementation.

- Base URL: configured via `VITE_API_BASE_URL` (frontend) and served by FastAPI.
- Content type: `application/json` for all requests/responses.
- Casing: **snake_case** on the wire. The frontend maps to camelCase in `src/lib/api.ts`.
- Auth: none for v1 (internal tool). Add bearer auth later via `Authorization: Bearer <token>`.
- Errors: `{ "error": { "code": "string", "message": "string", "details": {} } }` with a non-2xx HTTP status.
- CORS: allow Lovable preview + published origins, methods `GET, POST, DELETE, OPTIONS`, headers `Content-Type, Authorization`.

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
| GET    | `/api/recent-searches`            | List recent searches (optional, server-backed) |
| POST   | `/api/recent-searches`            | Push a recent search (optional)          |
| GET    | `/api/health`                     | Liveness probe                           |

---

## 2. Shared types

### 2.1 Coordinate / Polyline

```json
{ "lat": 57.7089, "lng": 11.9746 }
```

Polylines are `[[lat, lng], ...]` — matches what Leaflet (`RouteMap`,
`CorridorMap`) consumes directly.

### 2.2 Priority enum

```
HIGH | MEDIUM | LOW | INCOMPATIBLE
```

Mirrors `rank_metrics.py` exactly. The frontend's "Medium priority" tag
covers `fit_score` 50–79; "High priority" covers 80+.

### 2.3 Demand signal

```json
{
  "reliability": "official",   // official | rumor
  "recency": "new",            // new | old
  "specificity": "logistic",   // logistic | generic
  "source": "Press release 2026-03-12",
  "url": "https://example.com/press"
}
```

### 2.4 Charging node enum

```
origin | dest | near | yes | no
```

---

## 3. Endpoints

### 3.1 `POST /api/search`

Main search. Inputs come from the home form
(`src/routes/index.tsx`); outputs feed `src/routes/results.tsx`,
`CorridorMap`, `RouteMap`, and the company cards.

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

**Response 200**

```json
{
  "search_id": "5b2a…uuid",
  "route": {
    "origin":      { "name": "Gothenburg", "lat": 57.7089, "lng": 11.9746 },
    "destination": { "name": "Stockholm",  "lat": 59.3293, "lng": 18.0686 },
    "polyline":    [[57.7089, 11.9746], [58.41, 14.18], [59.3293, 18.0686]],
    "distance_km": 470,
    "duration_min": 330
  },
  "candidates": [
    {
      "id": "ikea-almhult",
      "name": "IKEA Industry",
      "industry": "Furniture",
      "city": "Älmhult",
      "address": "IKEAgatan 1, 343 36 Älmhult",
      "coords": { "lat": 56.5526, "lng": 14.1407 },
      "area_m2": 45000,

      "rank": {
        "final_score": 38.2,
        "feasibility": 0.78,
        "demand_points": 42.5,
        "co2_saved_kg": 312.4,
        "priority": "HIGH"
      },
      "fit_score": 84,

      "detour": {
        "polyline": [[57.7089, 11.9746], [56.55, 14.14], [59.3293, 18.0686]],
        "detour_miles": 4.2,
        "detour_min": 7,
        "route_match_score": 0.77
      },

      "inputs": {
        "weight_tons": 18,
        "capacity_fit": 0.82,
        "charging_node": "near",
        "compatible": true,
        "signals": [
          {
            "reliability": "official",
            "recency": "new",
            "specificity": "logistic",
            "source": "Press release 2026-03-12",
            "url": "https://example.com/press"
          }
        ]
      },

      "reasons": [
        "Recent capacity expansion announced (Mar 2026)",
        "Charging hub 4km from facility",
        "Westbound flow matches return leg"
      ],
      "contact": {
        "name": "Anna Lindqvist",
        "title": "Head of Inbound Logistics",
        "email": "a.lindqvist@example.com",
        "linkedin": "https://linkedin.com/in/example"
      }
    }
  ]
}
```

Sorted by `fit_score` desc. `INCOMPATIBLE` entries last (or omit — frontend
tolerates both).

### 3.2 `GET /api/companies/{company_id}`

Returns a single `Candidate` (same shape as in `/api/search`) with optional
extras for the detail view (e.g. `history`, `past_shipments`).

**Response 200**: `Candidate` object.
**Response 404**: standard error envelope.

### 3.3 `POST /api/outreach/generate`

Backs `OutreachDialog`.

**Request**

```json
{
  "company_id": "ikea-almhult",
  "search_id": "5b2a…uuid",
  "tone": "Professional",
  "lang": "EN"
}
```

- `tone`: `Professional | Concise | Sustainability-led`
- `lang`: `EN | SV`

**Response 200**

```json
{
  "subject": "Reducing empty miles on your Älmhult ↔ Gothenburg lane",
  "body": "Hi {Name},\n\n…\n\n{Sender}"
}
```

### 3.4 `GET /api/saved`

```json
{
  "items": [
    {
      "company": { /* Candidate */ },
      "saved_at": "2026-04-18T10:12:00Z",
      "draft": { "subject": "…", "body": "…" }   // optional
    }
  ]
}
```

### 3.5 `POST /api/saved`

```json
{
  "company_id": "ikea-almhult",
  "search_id": "5b2a…uuid",
  "draft": { "subject": "…", "body": "…" }   // optional
}
```

**Response 200**: `{ "saved": true }`

### 3.6 `DELETE /api/saved/{company_id}`

**Response 200**: `{ "saved": false }`

### 3.7 `GET /api/recent-searches`

```json
{
  "items": [
    { "from": "Gothenburg", "to": "Stockholm", "date": "2026-04-19",
      "truck_type": "Electric — Class 8", "capacity": "33 pallets",
      "ts": "2026-04-18T09:00:00Z" }
  ]
}
```

### 3.8 `POST /api/recent-searches`

Body: same shape as one item (without `ts`). Server stamps `ts`.
**Response 200**: `{ "ok": true }`.

### 3.9 `GET /api/health`

```json
{ "status": "ok", "version": "1.0.0" }
```

---

## 4. Pydantic models (FastAPI)

Drop into `app/schemas.py`. Targets Pydantic v2.

```python
from __future__ import annotations
from datetime import datetime, date
from enum import Enum
from typing import List, Optional, Tuple
from pydantic import BaseModel, Field, EmailStr, HttpUrl, ConfigDict


# ---------- enums ----------

class Priority(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    INCOMPATIBLE = "INCOMPATIBLE"

class Reliability(str, Enum):
    official = "official"
    rumor = "rumor"

class Recency(str, Enum):
    new = "new"
    old = "old"

class Specificity(str, Enum):
    logistic = "logistic"
    generic = "generic"

class ChargingNode(str, Enum):
    origin = "origin"
    dest = "dest"
    near = "near"
    yes = "yes"
    no = "no"

class Tone(str, Enum):
    professional = "Professional"
    concise = "Concise"
    sustainability_led = "Sustainability-led"

class Lang(str, Enum):
    EN = "EN"
    SV = "SV"


# ---------- primitives ----------

LatLng = Tuple[float, float]   # [lat, lng]

class Coord(BaseModel):
    lat: float
    lng: float

class Place(BaseModel):
    name: str
    lat: float
    lng: float


# ---------- search ----------

class SearchRequest(BaseModel):
    from_: str = Field(alias="from", min_length=1, max_length=120)
    to: str = Field(min_length=1, max_length=120)
    date: date
    truck_type: str = Field(min_length=1, max_length=80)
    capacity: str = Field(min_length=1, max_length=40)

    model_config = ConfigDict(populate_by_name=True)


class Route(BaseModel):
    origin: Place
    destination: Place
    polyline: List[LatLng]
    distance_km: float
    duration_min: int


# ---------- ranking ----------

class DemandSignal(BaseModel):
    reliability: Reliability
    recency: Recency
    specificity: Specificity
    source: Optional[str] = None
    url: Optional[HttpUrl] = None


class RankResult(BaseModel):
    final_score: float
    feasibility: float
    demand_points: float
    co2_saved_kg: float
    priority: Priority


class RankInputs(BaseModel):
    weight_tons: float
    capacity_fit: float = Field(ge=0.0, le=1.0)
    charging_node: ChargingNode
    compatible: bool
    signals: List[DemandSignal] = []


class Detour(BaseModel):
    polyline: List[LatLng]
    detour_miles: float
    detour_min: float
    route_match_score: float = Field(ge=0.0, le=1.0)


class Contact(BaseModel):
    name: Optional[str] = None
    title: Optional[str] = None
    email: Optional[EmailStr] = None
    linkedin: Optional[HttpUrl] = None


class Candidate(BaseModel):
    id: str
    name: str
    industry: Optional[str] = None
    city: Optional[str] = None
    address: Optional[str] = None
    coords: Coord
    area_m2: Optional[float] = None

    rank: RankResult
    fit_score: int = Field(ge=0, le=100)

    detour: Detour
    inputs: RankInputs
    reasons: List[str] = []
    contact: Optional[Contact] = None


class SearchResponse(BaseModel):
    search_id: str
    route: Route
    candidates: List[Candidate]


# ---------- outreach ----------

class OutreachRequest(BaseModel):
    company_id: str
    search_id: Optional[str] = None
    tone: Tone = Tone.professional
    lang: Lang = Lang.EN


class OutreachResponse(BaseModel):
    subject: str
    body: str


# ---------- saved ----------

class SavedItem(BaseModel):
    company: Candidate
    saved_at: datetime
    draft: Optional[OutreachResponse] = None


class SavedListResponse(BaseModel):
    items: List[SavedItem]


class SaveRequest(BaseModel):
    company_id: str
    search_id: Optional[str] = None
    draft: Optional[OutreachResponse] = None


# ---------- recent searches ----------

class RecentSearch(BaseModel):
    from_: str = Field(alias="from")
    to: str
    date: date
    truck_type: str
    capacity: str
    ts: Optional[datetime] = None

    model_config = ConfigDict(populate_by_name=True)


class RecentSearchesResponse(BaseModel):
    items: List[RecentSearch]


# ---------- errors ----------

class ApiError(BaseModel):
    code: str
    message: str
    details: dict | None = None


class ErrorResponse(BaseModel):
    error: ApiError
```

---

## 5. FastAPI skeleton

```python
# app/main.py
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from .schemas import (
    SearchRequest, SearchResponse,
    OutreachRequest, OutreachResponse,
    SavedListResponse, SaveRequest,
    RecentSearch, RecentSearchesResponse,
    Candidate,
)

app = FastAPI(title="Backhaul Copilot API", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "https://einride-backhaul.lovable.app",
        "https://*.lovable.app",
    ],
    allow_methods=["GET", "POST", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
)

@app.get("/api/health")
def health():
    return {"status": "ok", "version": "1.0.0"}

@app.post("/api/search", response_model=SearchResponse)
def search(req: SearchRequest) -> SearchResponse:
    # 1. geocode from/to
    # 2. compute corridor polyline
    # 3. load candidates from CSV / DB
    # 4. for each: compute detour, inputs -> rank_lead() -> RankResult
    # 5. compute fit_score = score_to_fit(final_score, priority)
    # 6. sort by fit_score desc
    ...

@app.get("/api/companies/{company_id}", response_model=Candidate)
def company(company_id: str) -> Candidate:
    ...

@app.post("/api/outreach/generate", response_model=OutreachResponse)
def outreach(req: OutreachRequest) -> OutreachResponse:
    ...

@app.get("/api/saved", response_model=SavedListResponse)
def saved_list() -> SavedListResponse: ...

@app.post("/api/saved")
def saved_add(req: SaveRequest):
    return {"saved": True}

@app.delete("/api/saved/{company_id}")
def saved_remove(company_id: str):
    return {"saved": False}

@app.get("/api/recent-searches", response_model=RecentSearchesResponse)
def recent_list() -> RecentSearchesResponse: ...

@app.post("/api/recent-searches")
def recent_add(req: RecentSearch):
    return {"ok": True}
```

---

## 6. OpenAPI 3.1 spec

Save as `docs/openapi.yaml`. Importable into Swagger / Postman / `openapi-typescript`
to regenerate the frontend client.

```yaml
openapi: 3.1.0
info:
  title: Backhaul Copilot API
  version: 1.0.0
  description: Backend for the Einride Backhaul Copilot internal tool.

servers:
  - url: http://localhost:8000
  - url: https://api.einride-backhaul.example.com

paths:
  /api/health:
    get:
      summary: Liveness probe
      responses:
        "200":
          description: OK
          content:
            application/json:
              schema:
                type: object
                properties:
                  status: { type: string, example: ok }
                  version: { type: string, example: 1.0.0 }

  /api/search:
    post:
      summary: Rank backhaul candidates for a route
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/SearchRequest" }
      responses:
        "200":
          description: OK
          content:
            application/json:
              schema: { $ref: "#/components/schemas/SearchResponse" }
        "400": { $ref: "#/components/responses/Error" }

  /api/companies/{company_id}:
    get:
      summary: Get a single company
      parameters:
        - in: path
          name: company_id
          required: true
          schema: { type: string }
      responses:
        "200":
          description: OK
          content:
            application/json:
              schema: { $ref: "#/components/schemas/Candidate" }
        "404": { $ref: "#/components/responses/Error" }

  /api/outreach/generate:
    post:
      summary: Generate an outreach email draft
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/OutreachRequest" }
      responses:
        "200":
          description: OK
          content:
            application/json:
              schema: { $ref: "#/components/schemas/OutreachResponse" }

  /api/saved:
    get:
      summary: List saved companies
      responses:
        "200":
          description: OK
          content:
            application/json:
              schema: { $ref: "#/components/schemas/SavedListResponse" }
    post:
      summary: Save a company
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/SaveRequest" }
      responses:
        "200":
          description: OK
          content:
            application/json:
              schema:
                type: object
                properties: { saved: { type: boolean } }

  /api/saved/{company_id}:
    delete:
      summary: Unsave a company
      parameters:
        - in: path
          name: company_id
          required: true
          schema: { type: string }
      responses:
        "200":
          description: OK
          content:
            application/json:
              schema:
                type: object
                properties: { saved: { type: boolean } }

  /api/recent-searches:
    get:
      summary: List recent searches
      responses:
        "200":
          description: OK
          content:
            application/json:
              schema: { $ref: "#/components/schemas/RecentSearchesResponse" }
    post:
      summary: Push a recent search
      requestBody:
        required: true
        content:
          application/json:
            schema: { $ref: "#/components/schemas/RecentSearch" }
      responses:
        "200":
          description: OK
          content:
            application/json:
              schema:
                type: object
                properties: { ok: { type: boolean } }

components:
  responses:
    Error:
      description: Error
      content:
        application/json:
          schema: { $ref: "#/components/schemas/ErrorResponse" }

  schemas:
    LatLng:
      type: array
      minItems: 2
      maxItems: 2
      items: { type: number }
      description: "[lat, lng]"

    Coord:
      type: object
      required: [lat, lng]
      properties:
        lat: { type: number }
        lng: { type: number }

    Place:
      type: object
      required: [name, lat, lng]
      properties:
        name: { type: string }
        lat: { type: number }
        lng: { type: number }

    Priority:
      type: string
      enum: [HIGH, MEDIUM, LOW, INCOMPATIBLE]

    ChargingNode:
      type: string
      enum: [origin, dest, near, yes, no]

    Tone:
      type: string
      enum: [Professional, Concise, Sustainability-led]

    Lang:
      type: string
      enum: [EN, SV]

    DemandSignal:
      type: object
      required: [reliability, recency, specificity]
      properties:
        reliability: { type: string, enum: [official, rumor] }
        recency:     { type: string, enum: [new, old] }
        specificity: { type: string, enum: [logistic, generic] }
        source:      { type: string, nullable: true }
        url:         { type: string, format: uri, nullable: true }

    SearchRequest:
      type: object
      required: [from, to, date, truck_type, capacity]
      properties:
        from:       { type: string }
        to:         { type: string }
        date:       { type: string, format: date }
        truck_type: { type: string }
        capacity:   { type: string }

    Route:
      type: object
      required: [origin, destination, polyline, distance_km, duration_min]
      properties:
        origin:       { $ref: "#/components/schemas/Place" }
        destination:  { $ref: "#/components/schemas/Place" }
        polyline:
          type: array
          items: { $ref: "#/components/schemas/LatLng" }
        distance_km:  { type: number }
        duration_min: { type: integer }

    RankResult:
      type: object
      required: [final_score, feasibility, demand_points, co2_saved_kg, priority]
      properties:
        final_score:   { type: number }
        feasibility:   { type: number }
        demand_points: { type: number }
        co2_saved_kg:  { type: number }
        priority:      { $ref: "#/components/schemas/Priority" }

    RankInputs:
      type: object
      required: [weight_tons, capacity_fit, charging_node, compatible, signals]
      properties:
        weight_tons:   { type: number }
        capacity_fit:  { type: number, minimum: 0, maximum: 1 }
        charging_node: { $ref: "#/components/schemas/ChargingNode" }
        compatible:    { type: boolean }
        signals:
          type: array
          items: { $ref: "#/components/schemas/DemandSignal" }

    Detour:
      type: object
      required: [polyline, detour_miles, detour_min, route_match_score]
      properties:
        polyline:
          type: array
          items: { $ref: "#/components/schemas/LatLng" }
        detour_miles:      { type: number }
        detour_min:        { type: number }
        route_match_score: { type: number, minimum: 0, maximum: 1 }

    Contact:
      type: object
      properties:
        name:     { type: string, nullable: true }
        title:    { type: string, nullable: true }
        email:    { type: string, format: email, nullable: true }
        linkedin: { type: string, format: uri, nullable: true }

    Candidate:
      type: object
      required: [id, name, coords, rank, fit_score, detour, inputs]
      properties:
        id:       { type: string }
        name:     { type: string }
        industry: { type: string, nullable: true }
        city:     { type: string, nullable: true }
        address:  { type: string, nullable: true }
        coords:   { $ref: "#/components/schemas/Coord" }
        area_m2:  { type: number, nullable: true }
        rank:     { $ref: "#/components/schemas/RankResult" }
        fit_score: { type: integer, minimum: 0, maximum: 100 }
        detour:   { $ref: "#/components/schemas/Detour" }
        inputs:   { $ref: "#/components/schemas/RankInputs" }
        reasons:
          type: array
          items: { type: string }
        contact:  { $ref: "#/components/schemas/Contact" }

    SearchResponse:
      type: object
      required: [search_id, route, candidates]
      properties:
        search_id: { type: string }
        route:     { $ref: "#/components/schemas/Route" }
        candidates:
          type: array
          items: { $ref: "#/components/schemas/Candidate" }

    OutreachRequest:
      type: object
      required: [company_id, tone, lang]
      properties:
        company_id: { type: string }
        search_id:  { type: string, nullable: true }
        tone:       { $ref: "#/components/schemas/Tone" }
        lang:       { $ref: "#/components/schemas/Lang" }

    OutreachResponse:
      type: object
      required: [subject, body]
      properties:
        subject: { type: string }
        body:    { type: string }

    SavedItem:
      type: object
      required: [company, saved_at]
      properties:
        company:  { $ref: "#/components/schemas/Candidate" }
        saved_at: { type: string, format: date-time }
        draft:    { $ref: "#/components/schemas/OutreachResponse" }

    SavedListResponse:
      type: object
      required: [items]
      properties:
        items:
          type: array
          items: { $ref: "#/components/schemas/SavedItem" }

    SaveRequest:
      type: object
      required: [company_id]
      properties:
        company_id: { type: string }
        search_id:  { type: string, nullable: true }
        draft:      { $ref: "#/components/schemas/OutreachResponse" }

    RecentSearch:
      type: object
      required: [from, to, date, truck_type, capacity]
      properties:
        from:       { type: string }
        to:         { type: string }
        date:       { type: string, format: date }
        truck_type: { type: string }
        capacity:   { type: string }
        ts:         { type: string, format: date-time, nullable: true }

    RecentSearchesResponse:
      type: object
      required: [items]
      properties:
        items:
          type: array
          items: { $ref: "#/components/schemas/RecentSearch" }

    ApiError:
      type: object
      required: [code, message]
      properties:
        code:    { type: string }
        message: { type: string }
        details: { type: object, nullable: true }

    ErrorResponse:
      type: object
      required: [error]
      properties:
        error: { $ref: "#/components/schemas/ApiError" }
```

---

## 7. Implementation notes

- **Ranking parity**: port `rank_metrics.py` 1:1 in the backend, or call the
  Python module directly. The frontend expects identical numbers.
- **`fit_score`** is computed server-side via the same curve as
  `scoreToFit()` in `src/lib/backhaulRanker.ts`:
  ```
  fit = 20 + 60 * (1 - exp(-final_score / 30))
            + 19 * (1 - exp(-final_score / 120))
  ```
  Clamped to `[10, 99]`. `INCOMPATIBLE` → `0`.
- **Polylines**: serve `[lat, lng]` (not GeoJSON `[lng, lat]`) to match
  Leaflet usage.
- **Sort**: candidates desc by `fit_score`. Ties broken by `final_score`,
  then alphabetical `name`.
- **Pagination**: not needed for v1 (≤ ~50 candidates per search). Add
  `limit`/`cursor` later if needed.
- **Caching**: `/api/search` is deterministic for a given `(from, to, date,
  truck_type, capacity)` — safe to cache for ~1h.
