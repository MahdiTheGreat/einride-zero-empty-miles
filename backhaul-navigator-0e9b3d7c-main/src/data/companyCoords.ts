// Coordinates for each company in mockCompanies.ts (sourced from CSV lat/lon).
// Re-exported here for backwards compatibility with the existing import path.
import { COMPANY_GEO, companies } from "./mockCompanies";

export const COMPANY_COORDS: Record<
  string,
  { lat: number; lng: number; distanceFromRouteKm: number }
> = Object.fromEntries(
  companies.map((c) => {
    const g = COMPANY_GEO[c.id];
    // Approximate detour as km (1 min ≈ 1 km on motorway).
    return [c.id, { lat: g.lat, lng: g.lng, distanceFromRouteKm: Math.round(c.detourMin) }];
  }),
);
