from datetime import date, datetime
from enum import Enum
from typing import List, Optional, Tuple

from pydantic import BaseModel, ConfigDict, EmailStr, Field, HttpUrl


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

LatLng = Tuple[float, float]  # [lat, lng]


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

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "from": "Gothenburg",
                    "to": "Stockholm",
                    "date": "2026-04-19",
                    "truck_type": "Electric — Class 8",
                    "capacity": "33 pallets",
                }
            ]
        },
    )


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


class LanePricing(BaseModel):
    lane_price_eur: float
    base_price_eur: float
    volume_tier: str
    volume_factor: float
    frequency_tier: str
    frequency_factor: float
    detour_cost_eur: float
    cost_per_km_eur: float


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
    lane_pricing: Optional[LanePricing] = None

    detour: Detour
    inputs: RankInputs
    reasons: List[str] = []
    contact: Optional[Contact] = None

    # Display fields for frontend
    facility_type: Optional[str] = None
    freight_type: Optional[str] = None
    sni_code: Optional[str] = None
    sni_activity: Optional[str] = None
    source: Optional[str] = None


class SearchResponse(BaseModel):
    search_id: str
    route: Route
    candidates: List[Candidate]


# ---------- outreach ----------


class OutreachRequest(BaseModel):
    company_id: str = Field(examples=["db-schenker"])
    search_id: Optional[str] = Field(default=None, examples=["5b2a1234-abcd-5678-ef90-1234567890ab"])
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
    company_id: str = Field(examples=["db-schenker"])
    search_id: Optional[str] = Field(default=None, examples=["5b2a1234-abcd-5678-ef90-1234567890ab"])
    draft: Optional[OutreachResponse] = None


# ---------- recent searches ----------


class RecentSearch(BaseModel):
    from_: str = Field(alias="from")
    to: str
    date: date
    truck_type: str
    capacity: str
    ts: Optional[datetime] = None

    model_config = ConfigDict(
        populate_by_name=True,
        json_schema_extra={
            "examples": [
                {
                    "from": "Gothenburg",
                    "to": "Stockholm",
                    "date": "2026-04-19",
                    "truck_type": "Electric — Class 8",
                    "capacity": "33 pallets",
                }
            ]
        },
    )


class RecentSearchesResponse(BaseModel):
    items: List[RecentSearch]


# ---------- errors ----------


class ApiError(BaseModel):
    code: str
    message: str
    details: dict | None = None


class ErrorResponse(BaseModel):
    error: ApiError
