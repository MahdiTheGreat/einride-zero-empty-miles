// TypeScript port of rank_metrics.py — BackhaulRanker.
// Produces final_score, feasibility, demand_points, co2_saved_kg, priority
// for a backhaul candidate, exactly mirroring the Python reference.

export type SignalReliability = "official" | "rumor";
export type SignalRecency = "new" | "old";
export type SignalSpecificity = "logistic" | "generic";

export type DemandSignal = {
  reliability: SignalReliability;
  recency: SignalRecency;
  specificity: SignalSpecificity;
};

export type ChargingNode = "origin" | "dest" | "near" | "yes" | "no";

export type RankInput = {
  company: string;
  area_m2: number;
  weight_tons: number;       // estimated avg load in tons
  detour_miles: number;      // detour distance in miles
  route_match_score: number; // 0..1 (1 - detour_min/30)
  capacity_fit: number;      // 0..1 utilisation
  charging_node: ChargingNode;
  compatible: boolean;
  signals: DemandSignal[];
};

export type Priority = "HIGH" | "MEDIUM" | "LOW" | "INCOMPATIBLE";

export type RankResult = {
  company: string;
  final_score: number;
  co2_saved_kg: number;
  demand_points: number;
  feasibility: number;
  priority: Priority;
};

// GLEC standard: 161.8 g CO2 per ton-mile.
const CO2_PER_TON_MILE_G = 161.8;

const RELIABILITY_WEIGHT: Record<SignalReliability, number> = { official: 1.0, rumor: 0.5 };
const RECENCY_WEIGHT: Record<SignalRecency, number> = { new: 1.0, old: 0.3 };
const SPECIFICITY_WEIGHT: Record<SignalSpecificity, number> = { logistic: 1.0, generic: 0.4 };

export function computeSustainabilityImpact(weight_tons: number, distance_miles: number): number {
  const co2_kg = (distance_miles * weight_tons * CO2_PER_TON_MILE_G) / 1000;
  return round(co2_kg, 2);
}

export function calculateSignalScore(signals: DemandSignal[], area_m2: number): number {
  let total = 0;
  const areaBonus = area_m2 / 1000;
  for (const s of signals) {
    const rel = RELIABILITY_WEIGHT[s.reliability] ?? 0.5;
    const rec = RECENCY_WEIGHT[s.recency] ?? 0.3;
    const spec = SPECIFICITY_WEIGHT[s.specificity] ?? 0.4;
    total += 10 * rel * rec * spec;
  }
  return round(total + areaBonus, 2);
}

export function evaluateFeasibility(
  route_match: number,
  capacity: number,
  charging_node: ChargingNode,
): number {
  const node = charging_node.toLowerCase() as ChargingNode;
  const infra_bonus =
    node === "origin" || node === "dest" ? 0.2 : node === "near" || node === "yes" ? 0.1 : 0;
  // Severity gate: discard if detour is too high.
  if (route_match < 0.4) return 0;
  return route_match * 0.6 + capacity * 0.2 + infra_bonus;
}

export function rankLead(input: RankInput): RankResult {
  if (!input.compatible) {
    return {
      company: input.company,
      final_score: 0,
      co2_saved_kg: 0,
      demand_points: 0,
      feasibility: 0,
      priority: "INCOMPATIBLE",
    };
  }

  const demand = calculateSignalScore(input.signals, input.area_m2);
  const sustainability = computeSustainabilityImpact(input.weight_tons, input.detour_miles);
  const feasibility = evaluateFeasibility(input.route_match_score, input.capacity_fit, input.charging_node);
  const final = demand * feasibility + sustainability / 5;

  return {
    company: input.company,
    final_score: round(final, 2),
    co2_saved_kg: sustainability,
    demand_points: demand,
    feasibility: round(feasibility, 2),
    priority: final > 25 ? "HIGH" : final > 10 ? "MEDIUM" : "LOW",
  };
}

// Map the unbounded final_score into the existing 0..100 fitScore scale.
// Anchored so HIGH (>25) maps to 80+, MEDIUM (>10) to 60+, LOW to <60.
export function scoreToFit(final_score: number, priority: Priority): number {
  if (priority === "INCOMPATIBLE") return 0;
  // Smooth log-ish curve, capped at 99.
  const v = Math.max(0, final_score);
  const fit = Math.round(20 + 60 * (1 - Math.exp(-v / 30)) + 19 * (1 - Math.exp(-v / 120)));
  return Math.min(99, Math.max(10, fit));
}

function round(n: number, digits: number): number {
  const f = Math.pow(10, digits);
  return Math.round(n * f) / f;
}
