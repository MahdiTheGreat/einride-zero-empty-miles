import csv
import math
from pathlib import Path

# --- CONSTANTS FROM RESEARCH ---
# GLEC Standard: Average freight truck emits 161.8 grams of CO2 per ton-mile 
CO2_PER_TON_MILE_G = 161.8 
# Diesel creates approx 2.668 kg of CO2 per liter [2]
DIESEL_CO2_KG_PER_LITER = 2.668

def load_scraped_leads_from_csv(csv_path):
    """Load lead-like records from the provided CSV and map to signal schema."""
    leads = []
    if not csv_path.exists():
        print(f"Warning: CSV file not found at {csv_path}")
        return

    with csv_path.open(mode="r", encoding="utf-8", newline="") as file:
        reader = csv.DictReader(file)
        for row in reader:
            # Severity Gate: If incompatible, we still load it but the score will be 0
            is_compatible = row.get("compatible", "").lower() == "true"
            
            # Map CSV columns to "Demand Flow" Nodes (Image 2)
            # Node A: Structural (Expansion/Area), Node B: Operational (Volume), Node C: Hiring (Generic proxy)
            signals = []

            # Feasibility inputs: Detour time is a proxy for Route Match (Image 2)
            detour_min = float(row.get("detour_min", 0) or 0)
            # Route match score drops as detour increases (30 min max detour threshold)
            route_match_score = max(0.0, 1 - (detour_min / 30.0))

            leads.append({
                "company": row.get("company", "Unknown"),
                "area_m2": float(row.get("facility_area_m2", 0) or 0),
                "weight_tons": float(row.get("volume_weight", 0) or 0) * 20, # Assume 20 ton avg load 
                "detour_miles": detour_min * 0.62, # Approx 1 min = 1 km = 0.62 miles [3]
                "route_match_score": route_match_score,
                "capacity_fit": float(row.get("volume_weight", 0) or 0),
                "charging_node": row.get("charging_node", "no"),
                "compatible": is_compatible,
                "signals": signals,
            })
    return leads

class BackhaulRanker:
    def __init__(self):
        # Weights for Signal Quality (Image 2)
        self.quality_weights = {
            "reliability": {"official": 1.0, "rumor": 0.5},
            "recency": {"new": 1.0, "old": 0.3},
            "specificity": {"logistic": 1.0, "generic": 0.4}
        }
        
    def compute_sustainability_impact(self, weight_tons, distance_miles):
        """GLEC/EDF Formula: $$Savings = Weight \times Distance \times 161.8$$ """
        co2_saved_kg = (distance_miles * weight_tons * CO2_PER_TON_MILE_G) / 1000
        return round(co2_saved_kg, 2)

    def calculate_signal_score(self, signals, area_m2):
        """Implements 'Demand Flow' logic (Node A + B + C) from Image 2."""
        total_demand_score = 0
        area_bonus = area_m2 / 1000  # Structural scale (Node A)

        for signal in signals:
            rel = self.quality_weights["reliability"].get(signal.get("reliability"), 0.5)
            rec = self.quality_weights["recency"].get(signal.get("recency"), 0.3)
            spec = self.quality_weights["specificity"].get(signal.get("specificity"), 0.4)
            
            # Base logic: Multiple quality gates define the signal strength
            total_demand_score += (10 * rel * rec * spec)
            
        return round(total_demand_score + area_bonus, 2)

    def evaluate_feasibility(self, route_match, capacity, charging_node):
        """Feasibility Layer: Route Match + Capacity + Charging Bonus [4]"""
        # Charging node proximity bonus (Origin/Dest are ideal for electric fleets)
        infra_bonus = 0.2 if charging_node.lower() in ["origin", "dest"] else 0.1 if charging_node.lower() in ["near", "yes"] else 0
        
        if route_match < 0.4: # Severity gate: discard if detour is too high
            return 0
        
        return (route_match * 0.6) + (capacity * 0.2) + infra_bonus

    def rank_lead(self, lead):
        """Computes the final Integrated Opportunity Score (IOS) [Image 2, Image 3]"""
        # 1. SEVERITY GATE
        if not lead["compatible"]:
            return self._empty_result(lead["company"])

        # 2. COMPUTE PILLARS
        demand_score = self.calculate_signal_score(lead["signals"], lead["area_m2"])
        sustainability_score = self.compute_sustainability_impact(lead["weight_tons"], lead["detour_miles"])
        feasibility = self.evaluate_feasibility(lead["route_match_score"], lead["capacity_fit"], lead["charging_node"])
        
        # 3. FINAL RANKING (Demand * Feasibility + Sustainability Reward)
        # Sustainability reward encourages "High Impact" deals (Image 3)
        final_score = (demand_score * feasibility) + (sustainability_score / 5)
        
        return {
            "company": lead["company"],
            "final_score": round(final_score, 2),
            "co2_saved_kg": sustainability_score,
            "demand_points": demand_score,
            "feasibility": round(feasibility, 2),
            "priority": "HIGH" if final_score > 25 else "MEDIUM" if final_score > 10 else "LOW"
        }

    def _empty_result(self, company):
        return {"company": company, "final_score": 0, "co2_saved_kg": 0, "demand_points": 0, "feasibility": 0, "priority": "INCOMPATIBLE"}

# --- TEST BLOCK ---
if __name__ == "__main__":
    ranker = BackhaulRanker()
    # Path assuming standard hackathon repo structure: project/src/ranking_metrics.py
    csv_file = Path(__file__).resolve().parent.parent / "data" / "backhaul_candidates.csv"
    
    leads = load_scraped_leads_from_csv(csv_file)
    results = [ranker.rank_lead(l) for l in leads]
    sorted_results = sorted(results, key=lambda x: x['final_score'], reverse=True)
    
    print(f"{'Company':<25} | {'Score':<8} | {'Feasibility':<12} | {'CO2 (kg)':<10} | {'Priority'}")
    print("-" * 80)
    for res in sorted_results:
      
        print(f"{res['company']:<25} | {res['final_score']:<8} | {res['feasibility']:<12} | {res['co2_saved_kg']:<10} | {res['priority']}")