// API client for the FastAPI backend.
// In dev mode, Vite proxies /api → http://localhost:8000.
// In production, the FastAPI serves the built frontend so same-origin works.

const BASE = "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...init?.headers },
    ...init,
  });
  if (!res.ok) {
    const body = await res.text().catch(() => "");
    throw new Error(`API ${res.status}: ${body}`);
  }
  return res.json();
}

// --- Types matching backend schemas ---

export type Coord = { lat: number; lng: number };
export type Place = { name: string; lat: number; lng: number };
export type LatLng = [number, number];

export type RankResult = {
  final_score: number;
  feasibility: number;
  demand_points: number;
  co2_saved_kg: number;
  priority: "HIGH" | "MEDIUM" | "LOW" | "INCOMPATIBLE";
};

export type LanePricing = {
  lane_price_eur: number;
  base_price_eur: number;
  volume_tier: string;
  volume_factor: number;
  frequency_tier: string;
  frequency_factor: number;
  detour_cost_eur: number;
  cost_per_km_eur: number;
};

export type Detour = {
  polyline: LatLng[];
  detour_miles: number;
  detour_min: number;
  route_match_score: number;
};

export type RankInputs = {
  weight_tons: number;
  capacity_fit: number;
  charging_node: string;
  compatible: boolean;
  signals: unknown[];
};

export type Candidate = {
  id: string;
  name: string;
  industry: string | null;
  city: string | null;
  address: string | null;
  coords: Coord;
  area_m2: number | null;
  rank: RankResult;
  fit_score: number;
  lane_pricing: LanePricing | null;
  detour: Detour;
  inputs: RankInputs;
  reasons: string[];
  contact: { name?: string; title?: string; email?: string; linkedin?: string } | null;
  facility_type: string | null;
  freight_type: string | null;
  sni_code: string | null;
  sni_activity: string | null;
  source: string | null;
};

export type Route = {
  origin: Place;
  destination: Place;
  polyline: LatLng[];
  distance_km: number;
  duration_min: number;
};

export type SearchResponse = {
  search_id: string;
  route: Route;
  candidates: Candidate[];
};

export type OutreachResponse = {
  subject: string;
  body: string;
};

export type SavedItem = {
  company: Candidate;
  saved_at: string;
  draft: OutreachResponse | null;
};

// --- API calls ---

export async function apiSearch(params: {
  from: string;
  to: string;
  date: string;
  truck_type: string;
  capacity: string;
}): Promise<SearchResponse> {
  return request<SearchResponse>("/search", {
    method: "POST",
    body: JSON.stringify({
      from: params.from,
      to: params.to,
      date: params.date,
      truck_type: params.truck_type,
      capacity: params.capacity,
    }),
  });
}

export async function apiGetCompany(companyId: string): Promise<Candidate> {
  return request<Candidate>(`/companies/${encodeURIComponent(companyId)}`);
}

export async function apiGenerateOutreach(params: {
  company_id: string;
  tone: "Professional" | "Concise" | "Sustainability-led";
  lang: "EN" | "SV";
}): Promise<OutreachResponse> {
  return request<OutreachResponse>("/outreach/generate", {
    method: "POST",
    body: JSON.stringify(params),
  });
}

export async function apiGetSaved(): Promise<{ items: SavedItem[] }> {
  return request<{ items: SavedItem[] }>("/saved");
}

export async function apiSaveCompany(companyId: string): Promise<void> {
  await request("/saved", {
    method: "POST",
    body: JSON.stringify({ company_id: companyId }),
  });
}

export async function apiRemoveSaved(companyId: string): Promise<void> {
  await request(`/saved/${encodeURIComponent(companyId)}`, {
    method: "DELETE",
  });
}

export async function apiGetRecentSearches(): Promise<{
  items: { from: string; to: string; date: string; truck_type: string; capacity: string }[];
}> {
  return request("/recent-searches");
}

export async function apiAddRecentSearch(search: {
  from: string;
  to: string;
  date: string;
  truck_type: string;
  capacity: string;
}): Promise<void> {
  await request("/recent-searches", {
    method: "POST",
    body: JSON.stringify(search),
  });
}
