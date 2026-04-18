import csv
from pathlib import Path

# GLEC V3.1 (2025) FTL Well-to-Wheel standard
# The value below represents total WTW intensity in gCO2e/ton-mile,
# where WTW = WTT (Well-to-Tank) + TTW (Tank-to-Wheel).
CO2_PER_TON_MILE_G = 139.0
# Swedish EPA / SCB 2024 Standard for MK1 Diesel (6% bio-blend)
# According to the Drivkraft Sverige 2024 Calculation Factors,
# Using local values increases "Reliability Weight" to 1.0 (Image 2)
DIESEL_CO2_KG_PER_LITER = 2.34 # THAT'S A BASELINE NOT TO COMPUTE FORMULA, JUST FOR REFERENCE

# Prior weights by 2-digit SNI division (aligned with src/scrape.py)
SNI_WEIGHTS: dict[str, float] = {
    "52": 1.00,  # warehousing — pure logistics
    "49": 1.00,  # road freight operators
    "29": 0.90,  # automotive manufacturing
    "46": 0.85,  # wholesale DCs
    "28": 0.75,  # machinery manufacturing
    "11": 0.65,  # beverage mfg (partly ambient)
    "10": 0.60,  # food mfg (mostly cold chain)
    "21": 0.40,  # pharma (incompatible but keep for visibility)
    "20": 0.30,  # chemicals (mostly incompatible)
}


def _sni_division(sni_code):
    """Extract 2-digit division from SNI code (e.g. 46.43 -> 46)."""
    if not sni_code:
        return ""
    return str(sni_code).split(".")[0].zfill(2)


def get_sni_weight(sni_code):
    """Return prior industry weight; unknown divisions get neutral weight."""
    division = _sni_division(sni_code)
    return SNI_WEIGHTS.get(division, 0.50)


def _to_float(value, default=0.0):
    """Parse numeric CSV values safely."""
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def load_scraped_leads_from_csv(csv_path):
    """Load lead-like records from the provided CSV and map to signal schema."""
    leads = []
    if not csv_path.exists():
        print(f"Warning: CSV file not found at {csv_path}")
        return []

    with csv_path.open(mode="r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        for row in reader:
            # Feasibility inputs: Detour time is a proxy for Route Match (Image 2)
            detour_min = _to_float(row.get("detour_min"), 0.0)
            # Route match score drops as detour increases (60 min max detour threshold)
            route_match_score = max(0.0, 1 - (detour_min / 60.0))

            area_m2 = _to_float(row.get("facility_area_m2"), 0.0)
            sni_code = row.get("sni_code", "")
            # Prefer precomputed SNI weight from CSV, otherwise infer from SNI code.
            sni_weight = _to_float(row.get("sni_weight"), get_sni_weight(sni_code))

            # candidates_raw.csv has no volume_weight; estimate shipment mass from facility area.
            # Keep estimate conservative and bounded so outliers don't dominate CO2 term.
            area_based_tons = max(4.0, min(24.0, area_m2 / 4000.0))
            weight_tons = area_based_tons * max(0.4, sni_weight)

            # infra bonus.
            charging_node = row.get("charging_node", "no")
            
            # closed deals
            closed_deals = int(row.get("closed_deals", 0))

            # candidates_raw.csv has no volume_weight; proxy capacity from area and SNI quality.
            area_capacity = min(area_m2 / 120000.0, 1.0) if area_m2 > 0 else 0.0
            capacity_fit = min(1.0, (0.6 * area_capacity) + (0.4 * sni_weight))

            leads.append({
                "company": row.get("company_name", row.get("company", "Unknown")),
                "sni_code": sni_code,
                "sni_weight": sni_weight,
                "area_m2": area_m2,
                "weight_tons": weight_tons,
                "detour_min": detour_min,
                "detour_miles": detour_min * 0.62,  # Approx 1 min = 1 km = 0.62 miles [3]
                "route_match_score": route_match_score,
                "capacity_fit": capacity_fit,
                "charging_node": charging_node,
                "closed_deals": closed_deals,
            })
            
    return leads

class BackhaulRanker:
    def __init__(self):
        # Weights for Signal Quality
        self.quality_weights = {
            "reliability": {"official": 1.0, "rumor": 0.5}
        }
        
    def estimate_capacity_fit(self, area_m2, sni_code, closed_deals):
          # 1. Structural Signal (0-1)
          s_str = min(1.0, float(area_m2) / 50000)

          # 2. Industry Intensity (0-1) - SNI lookup
          s_sni = get_sni_weight(sni_code)

          # 3. History/Likability Signal (0-1) - Following Image 3 Reward
          s_hist = min(1.0, float(closed_deals) / 5)

          return (0.5 * s_str) + (0.3 * s_sni) + (0.2 * s_hist)
        
    def compute_sustainability_score(self, weight_tons, distance_miles):
        """GLEC/EDF Formula: $$Savings = Weight \times Distance \times CO2_PER_TON_MILE_G$$"""
        co2_saved_kg = (distance_miles * weight_tons * CO2_PER_TON_MILE_G) / 1000
        return round(co2_saved_kg, 2)

    def compute_reliability_score(self, closed_deals, area_m2):
        deal_score = min(1.0, float(closed_deals) / 10.0)
        area_bonus = min(1.0, float(area_m2) / 50000.0)

        return round((0.7 * deal_score) + (0.3 * area_bonus), 2)
        

    def compute_feasibility_score(self, detour_min, capacity, charging_node):
        """Feasibility Layer: Route Match + Capacity + Charging Bonus [4]"""
        route_match = max(0.0, 1 - (detour_min / 60.0))  # Lower detour means better route fit
        capacity_fit = capacity
        infra_score = 0.2 if charging_node.lower() == "yes" else 0.1 if charging_node.lower() == "near" else 0
        
        
        if route_match < 0.4: # Severity gate: discard if detour is too high
            return 0
        
        return (route_match * 0.6) + (capacity_fit * 0.2) + infra_score

    def score_lead(self, lead):
        """Compute the raw opportunity score for a single lead."""
        reliability_score = self.compute_reliability_score(lead["closed_deals"], lead["area_m2"])
        feasibility_score = self.compute_feasibility_score(lead["detour_min"], lead["capacity_fit"], lead["charging_node"])
        sustainability_score = self.compute_sustainability_score(lead["weight_tons"], lead["detour_miles"])
        sni_weight = lead.get("sni_weight", get_sni_weight(lead.get("sni_code", "")))
        sustainability_component = min(1.0, sustainability_score / 20.0) # "/ 20" is a scaling factor to keep sustainability in a comparable range with other scores.
        
        # Raw score before normalization. This keeps the three main pillars explicit.
        core_score = (0.40 * reliability_score) + (0.35 * feasibility_score) + (0.25 * sustainability_component)
        
        return {
            "company": lead["company"],
            "raw_score": round(core_score * 100 * sni_weight, 4),
            "co2_saved_kg": sustainability_score,
            "reliability_score": reliability_score,
            "feasibility_score": round(feasibility_score, 2),
            "sustainability_score": sustainability_score,
            "demand_points": reliability_score,
            "feasibility": round(feasibility_score, 2),
            "sni_weight": round(sni_weight, 2),
        }

    def rank_leads(self, leads):
        """Score all leads, normalize raw scores to 0-100, and assign priority."""
        scored = [self.score_lead(lead) for lead in leads]
        if not scored:
            return []

        raw_scores = [item["raw_score"] for item in scored]
        min_score = min(raw_scores)
        max_score = max(raw_scores)

        for item in scored:
            if max_score == min_score:
                normalized_score = 100.0
            else:
                normalized_score = ((item["raw_score"] - min_score) / (max_score - min_score)) * 100.0

            item["final_score"] = round(normalized_score, 2)
            if normalized_score >= 70:
                item["priority"] = "HIGH"
            elif normalized_score >= 40:
                item["priority"] = "MEDIUM"
            else:
                item["priority"] = "LOW"

        return sorted(scored, key=lambda item: item["final_score"], reverse=True)

# --- TEST BLOCK ---
if __name__ == "__main__":
    ranker = BackhaulRanker()
    # Path assuming standard hackathon repo structure: project/src/ranking_metrics.py
    csv_file = Path(__file__).resolve().parent.parent / "data" / "candidates_raw.csv"
    
    leads = load_scraped_leads_from_csv(csv_file)
    sorted_results = ranker.rank_leads(leads)
    
    print(f"{'Company':<25} | {'Score':<8} | {'Raw':<8} | {'Reliability':<12} | {'Feasibility':<12} | {'Sustainability':<14} | {'SNI W':<6} | {'Priority'}")
    print("-" * 80)
    for res in sorted_results:
        print(f"{res['company']:<25} | {res['final_score']:<8} | {res['raw_score']:<8} | {res['reliability_score']:<12} | {res['feasibility_score']:<12} | {res['sustainability_score']:<14} | {res['sni_weight']:<6} | {res['priority']}")
        
    # save the results to a CSV for further analysis
    output_csv = Path(__file__).resolve().parent.parent / "data" / "ranked_leads.csv"
    with output_csv.open(mode="w", encoding="utf-8", newline="") as file:
        fieldnames = ["company", "final_score", "raw_score", "reliability_score", "feasibility_score", "sustainability_score", "demand_points", "feasibility", "sni_weight", "co2_saved_kg", "priority"]
        writer = csv.DictWriter(file, fieldnames=fieldnames)
        writer.writeheader()
        for res in sorted_results:
            writer.writerow(res)