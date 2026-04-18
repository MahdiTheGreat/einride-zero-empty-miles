# Backhaul Route Ranking Metric

## Purpose
This document defines the scoring metric used to rank candidate backhaul opportunities. It is aligned with the implementation in [src/rank_metrics.py](src/rank_metrics.py) and the API service in [app/services/search.py](app/services/search.py).

The final result emphasizes three main pillars:
1. Reliability
2. Feasibility
3. Sustainability

Industry freight propensity (SNI prior) remains a multiplier that nudges the ranking toward more likely freight-heavy sectors.

## Data Inputs
From [data/candidates_raw.csv](data/candidates_raw.csv), the metric consumes:
1. Company identity and context
- company_name, facility_area_m2, charging_node, lat, lon

2. Operational fit proxies
- detour_min, volume_score, closed_deals

3. Industry prior
- sni_code (mapped to sni_weight)

## Variable Construction
The loader in [src/rank_metrics.py](src/rank_metrics.py) builds model variables as follows.

1. Route match from detour
$$
RouteMatch = \max\left(0, 1 - \frac{detour\_min}{60}\right)
$$

2. Capacity fit (estimated from area, SNI, and deal history)
$$
CapacityFit = 0.5 \cdot \min\left(1, \frac{facility\_area\_m2}{50000}\right) + 0.3 \cdot SNIWeight + 0.2 \cdot \min\left(1, \frac{closed\_deals}{5}\right)
$$

3. Estimated load in tons (with floor of 4 tons)
$$
WeightTons = \max\left(4, \min\left(24, \frac{facility\_area\_m2}{4000}\right)\right) \cdot \max(0.4, SNIWeight)
$$

When `volume_score > 0` is available from the pipeline, the API uses `volume_score x 20` instead. The floor ensures seed candidates with no area data still produce non-zero CO2 estimates.

4. Detour in miles
$$
DetourMiles = 0.62 \cdot detour\_min
$$

## SNI Industry Weight Layer
SNI division weights determine how likely a company is to have outbound freight:

$$
SNIWeight =
\begin{cases}
1.00, & division \in \{52, 49\} \\
0.90, & division = 29 \\
0.85, & division = 46 \\
0.75, & division = 28 \\
0.65, & division = 11 \\
0.60, & division = 10 \\
0.40, & division = 21 \\
0.30, & division = 20 \\
0.50, & otherwise
\end{cases}
$$

## Feasibility Layer
Feasibility combines route fit, capacity, and charging infrastructure proximity.

Charging bonus:
$$
InfraBonus =
\begin{cases}
0.2, & charging\_node = \text{"yes"} \\
0.1, & charging\_node = \text{"near"} \\
0, & otherwise
\end{cases}
$$

Feasibility score:
$$
Feasibility =
\begin{cases}
0, & RouteMatch < 0.4 \\
0.6 \cdot RouteMatch + 0.2 \cdot CapacityFit + InfraBonus, & otherwise
\end{cases}
$$

## Sustainability Layer
Uses the GLEC V3.1 (2025) Well-to-Wheel standard:
$$
CO2Saved_{kg} = \frac{DetourMiles \cdot WeightTons \cdot 139.0}{1000}
$$

The factor 139.0 g CO2e/ton-mile is the total WTW intensity (WTT + TTW).

## Final Ranking Metric

### Reliability Score
$$
Reliability = 0.7 \cdot \min\left(1, \frac{closed\_deals}{10}\right) + 0.3 \cdot \min\left(1, \frac{facility\_area\_m2}{50000}\right)
$$

### Sustainability Component (scaled to 0-1)
$$
SustainabilityComponent = \min\left(1, \frac{CO2Saved_{kg}}{20}\right)
$$

### Core Score
$$
CoreScore = 0.40 \cdot Reliability + 0.35 \cdot Feasibility + 0.25 \cdot SustainabilityComponent
$$

### Raw Score (industry-weighted)
$$
RawScore = 100 \cdot CoreScore \cdot SNIWeight
$$

### Final Score (normalized)
$$
FinalScore = \frac{RawScore - \min(RawScores)}{\max(RawScores) - \min(RawScores)} \times 100
$$

### Priority Tiers

| Priority | Condition |
|---|---|
| HIGH | FinalScore >= 70 |
| MEDIUM | 40 <= FinalScore < 70 |
| LOW | FinalScore < 40 |
| INCOMPATIBLE | compatible = false (score forced to 0) |

Note: When scoring a single candidate (e.g. in the API), RawScore is used directly without normalization, with the same tier thresholds applied.

## Revenue Estimation

Per-shipment lane pricing is computed in [src/revenue_estimator.py](src/revenue_estimator.py) based on **actual pickup-to-destination distance** (not full corridor):

$$
LanePrice = CostPerKm \times PickupToDestKm \times VolumeFactor \times FrequencyFactor + DetourCost
$$

Where:
- **CostPerKm** = 1.85 EUR/km (midpoint of 1.2-2.5 EUR/km electric truck corridor range)
- **PickupToDestKm** = haversine(candidate, Gothenburg) x 1.3 road detour factor
- **VolumeFactor**: high (0.90), normal (1.00), low (1.15) — derived from SNI code + facility area
- **FrequencyFactor**: daily (0.85), frequent (0.92), regular (1.00), occasional (1.10) — derived from employee count + volume score
- **DetourCost** = detour_min x CostPerKm

This means candidates near Stockholm generate ~EUR 955/shipment while candidates near Gothenburg generate much less, reflecting the actual haul distance.

## End-to-End Ranking Procedure
1. Load rows from [data/candidates_raw.csv](data/candidates_raw.csv).
2. Derive modeling variables (RouteMatch, CapacityFit, WeightTons, DetourMiles).
3. Compute Reliability, Feasibility, and Sustainability.
4. Compute SNIWeight from sni_code.
5. Compute RawScore.
6. Normalize RawScore across the full candidate set.
7. Assign priority from the normalized final score.
8. Compute lane pricing based on pickup-to-destination distance.
9. Sort candidates descending by FinalScore.
10. Publish ranked list with: company, score, feasibility, SNI weight, CO2, revenue, and priority.

## Customer-Facing Explanation

### Simple Narrative
"We rank each backhaul option using three questions:"
1. Is the opportunity reliable enough to trust? (deal history, facility scale)
2. Can we execute the pickup with minimal route disruption? (detour, capacity, charging)
3. How much CO2 can we avoid if we run this backhaul? (GLEC-standard savings)

"We also estimate per-shipment revenue based on the actual haul distance from each pickup point to Gothenburg."

### KPI Dashboard (shown in frontend)
For each candidate, the UI displays:
1. Fit Score (0-100, rounded from FinalScore)
2. Estimated lane revenue (EUR)
3. Feasibility score
4. Estimated CO2 saved (kg)
5. Detour minutes
6. Priority band (color-coded)
7. Color-coded detour route on the corridor map

## Implementation Traceability
- Scoring: [src/rank_metrics.py](src/rank_metrics.py)
- Revenue: [src/revenue_estimator.py](src/revenue_estimator.py)
- API integration: [app/services/search.py](app/services/search.py)
- Input data: [data/candidates_raw.csv](data/candidates_raw.csv)
