// Frontend Company type derived from backend Candidate.
// Enrichment fields (tags, descriptions, evidence) are generated from backend data.

import type { Candidate, RankResult } from "@/lib/api";

export type { RankResult } from "@/lib/api";

export type Company = {
  id: string;
  name: string;
  city: string;
  industry: string;
  fitScore: number;
  confidence: "High" | "Medium" | "Low";
  tags: string[];
  shortDescription: string;
  whyMatch: string;
  evidence: { label: string; detail: string; source: string }[];
  estimatedPotential: string;
  salesAngle: string;
  sustainabilityRelevance: "High" | "Medium" | "Low";
  locationAlongRoute: "Origin" | "Mid-corridor" | "Destination";
  rank: RankResult;
  detourMin: number;
  facilityType: string;
  freightType: string;
  sniCode: string;
  sniActivity: string;
  facilityAreaM2: number;
  source: string;
  lat: number;
  lng: number;
  lanePricing: Candidate["lane_pricing"];
};

// Stockholm ~ 59.33, Gothenburg ~ 57.71
const STOCKHOLM_LAT = 59.33;
const GOTHENBURG_LAT = 57.71;

function classifyLocation(lat: number): Company["locationAlongRoute"] {
  const midLat = (STOCKHOLM_LAT + GOTHENBURG_LAT) / 2; // ~58.52
  if (lat >= midLat + 0.5) return "Origin"; // near Stockholm
  if (lat <= midLat - 0.5) return "Destination"; // near Gothenburg
  return "Mid-corridor";
}

function classifyConfidence(priority: RankResult["priority"]): Company["confidence"] {
  if (priority === "HIGH") return "High";
  if (priority === "MEDIUM") return "Medium";
  return "Low";
}

function classifySustainability(co2: number): Company["sustainabilityRelevance"] {
  if (co2 >= 200) return "High";
  if (co2 >= 50) return "Medium";
  return "Low";
}

function generateTags(c: Candidate): string[] {
  const tags: string[] = [];
  if (c.facility_type) tags.push(capitalize(c.facility_type));
  if (c.industry) tags.push(c.industry);
  if (c.city) tags.push(c.city);
  if (c.freight_type && c.freight_type !== "dry_van") tags.push(capitalize(c.freight_type));
  if (c.inputs.charging_node === "origin" || c.inputs.charging_node === "dest") {
    tags.push("Charging node");
  }
  if (c.inputs.charging_node === "near" || c.inputs.charging_node === "yes") {
    tags.push("Near charging");
  }
  if (!c.inputs.compatible) tags.push("Incompatible");
  return tags.slice(0, 5);
}

function generateShortDescription(c: Candidate): string {
  const parts: string[] = [];
  const type = c.facility_type ? capitalize(c.facility_type) : "Facility";
  const area = c.area_m2 ? `${(c.area_m2 / 1000).toFixed(0)}k m²` : "";

  if (c.city && c.area_m2) {
    parts.push(`${type} in ${c.city} (${area}) — ${c.detour.detour_min.toFixed(0)} min detour from corridor.`);
  } else if (c.city) {
    parts.push(`${type} in ${c.city} — ${c.detour.detour_min.toFixed(0)} min detour from corridor.`);
  } else {
    parts.push(`${type} with ${c.detour.detour_min.toFixed(0)} min detour from corridor.`);
  }

  if (c.reasons.length > 0) {
    parts.push(c.reasons[0] + ".");
  }

  return parts.join(" ");
}

function generateWhyMatch(c: Candidate): string {
  if (c.reasons.length > 0) {
    return c.reasons.join(". ") + ".";
  }
  return `${c.name} scores ${c.fit_score}/100 fit with a ${c.detour.detour_min.toFixed(0)}-minute detour.`;
}

function generateEvidence(c: Candidate): Company["evidence"] {
  const evidence: Company["evidence"] = [];

  evidence.push({
    label: "Detour",
    detail: `+${c.detour.detour_min.toFixed(1)} min from corridor (${c.detour.detour_miles.toFixed(1)} miles)`,
    source: "OSRM routing",
  });

  if (c.area_m2) {
    evidence.push({
      label: "Facility",
      detail: `${c.area_m2.toLocaleString()} m² ${c.facility_type || "facility"}`,
      source: c.source === "seed" ? "Partner database" : "OSM data",
    });
  }

  if (c.rank.co2_saved_kg > 0) {
    evidence.push({
      label: "CO₂ savings",
      detail: `${c.rank.co2_saved_kg.toFixed(0)} kg CO₂ saved per trip (GLEC Standard)`,
      source: "Internal model",
    });
  }

  if (c.sni_code) {
    evidence.push({
      label: "Industry (SNI)",
      detail: c.sni_activity || `SNI ${c.sni_code}`,
      source: "ABPI / SCB",
    });
  }

  return evidence;
}

function generateEstimatedPotential(c: Candidate): string {
  if (!c.lane_pricing) return "—";
  const eur = c.lane_pricing.lane_price_eur;
  const weekly = Math.max(1, Math.round(c.rank.feasibility * 8));
  const arr = Math.round(eur * weekly * 52 / 1000);
  if (arr <= 0) return "—";
  return `${weekly}–${weekly + 3} weekly backhauls · ~€${arr}k ARR`;
}

function generateSalesAngle(c: Candidate): string {
  if (!c.inputs.compatible) {
    return `Cargo type (${c.freight_type || "unknown"}) is not compatible with current fleet. Monitor for future capability expansion.`;
  }
  if (c.rank.priority === "HIGH") {
    return "Strong corridor fit — lead with route efficiency and CO₂ reduction per shipment.";
  }
  if (c.rank.priority === "MEDIUM") {
    return "Moderate fit — position as flexible overflow or surge capacity on the corridor.";
  }
  return "Lower priority — consider as long-tail opportunity or revisit when route expands.";
}

function capitalize(s: string): string {
  return s.charAt(0).toUpperCase() + s.slice(1).replace(/_/g, " ");
}

export function candidateToCompany(c: Candidate): Company {
  return {
    id: c.id,
    name: c.name,
    city: c.city || "Unknown",
    industry: c.industry || "Unknown",
    fitScore: Math.round(c.rank.final_score),
    confidence: classifyConfidence(c.rank.priority),
    tags: generateTags(c),
    shortDescription: generateShortDescription(c),
    whyMatch: generateWhyMatch(c),
    evidence: generateEvidence(c),
    estimatedPotential: generateEstimatedPotential(c),
    salesAngle: generateSalesAngle(c),
    sustainabilityRelevance: classifySustainability(c.rank.co2_saved_kg),
    locationAlongRoute: classifyLocation(c.coords.lat),
    rank: c.rank,
    detourMin: c.detour.detour_min,
    facilityType: c.facility_type || "",
    freightType: c.freight_type || "",
    sniCode: c.sni_code || "",
    sniActivity: c.sni_activity || "",
    facilityAreaM2: c.area_m2 || 0,
    source: (c.source as "osm" | "seed") || "osm",
    lat: c.coords.lat,
    lng: c.coords.lng,
    lanePricing: c.lane_pricing,
  };
}
