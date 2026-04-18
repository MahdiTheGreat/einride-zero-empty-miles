# Backhaul Route Ranking Metric

## Purpose
This document defines the updated scoring metric used to rank candidate backhaul opportunities. It is aligned with the implementation in [src/rank_metrics.py](src/rank_metrics.py) and the input data schema in [data/backhaul_candidates.csv](data/backhaul_candidates.csv).

The metric combines three pillars:
1. Demand signal strength
2. Route and execution feasibility
3. Sustainability impact

It also applies a strict compatibility gate so unsuitable freight is automatically deprioritized.

## Data Inputs
From [data/backhaul_candidates.csv](data/backhaul_candidates.csv), the metric consumes:
1. Company identity and context
- company
- facility_area_m2
- charging_node

2. Operational fit proxies
- detour_min
- volume_weight

3. Constraint gate
- compatible

Field ignored by design:
- score

## Variable Construction
The loader in [src/rank_metrics.py](src/rank_metrics.py) builds model variables as follows.

1. Compatibility flag
$$
Compatible =
\begin{cases}
1, & compatible=true \\
0, & compatible=false
\end{cases}
$$

2. Route match from detour
$$
RouteMatch = \max\left(0, 1 - \frac{detour\_min}{30}\right)
$$

3. Capacity fit
$$
CapacityFit = volume\_weight
$$

4. Estimated load in tons
$$
WeightTons = 20 \cdot volume\_weight
$$

5. Detour in miles
$$
DetourMiles = 0.62 \cdot detour\_min
$$

6. Structural demand proxy
$$
AreaBonus = \frac{facility\_area\_m2}{1000}
$$

## Signal Quality Layer
Each signal is weighted by three quality multipliers:
1. Reliability: official=1.0, rumor=0.5
2. Recency: new=1.0, old=0.3
3. Specificity: logistic=1.0, generic=0.4

For each signal $i$:
$$
Signal_i = 10 \cdot Reliability_i \cdot Recency_i \cdot Specificity_i
$$

Demand score:
$$
DemandScore = \sum_i Signal_i + AreaBonus
$$

Notes:
1. The current code supports a list of signals and computes this formula directly.
2. If no signals are present, demand still includes the structural component via $AreaBonus$.

## Feasibility Layer
Feasibility combines route fit, capacity, and charging infrastructure proximity.

Charging bonus:
$$
InfraBonus =
\begin{cases}
0.2, & charging\_node \in \{origin, dest\} \\
0.1, & charging\_node \in \{near, yes\} \\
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

Interpretation:
1. High detour candidates are rejected by a severity threshold.
2. Route quality remains the dominant component.
3. Charging proximity rewards EV-operationally convenient stops.

## Sustainability Layer
The model uses the GLEC factor in [src/rank_metrics.py](src/rank_metrics.py):
$$
CO2Saved_{kg} = \frac{DetourMiles \cdot WeightTons \cdot 161.8}{1000}
$$

This captures decarbonization impact for each potential backhaul.

## Final Ranking Metric
For compatible leads:
$$
FinalScore = DemandScore \cdot Feasibility + \frac{CO2Saved_{kg}}{5}
$$

For incompatible leads:
$$
FinalScore = 0
$$

Priority tiers:
1. HIGH if $FinalScore > 25$
2. MEDIUM if $10 < FinalScore \leq 25$
3. LOW if $FinalScore \leq 10$
4. INCOMPATIBLE when compatibility gate fails

## End-to-End Ranking Procedure
1. Load rows from [data/backhaul_candidates.csv](data/backhaul_candidates.csv).
2. Derive modeling variables (RouteMatch, CapacityFit, WeightTons, DetourMiles, AreaBonus).
3. Apply compatibility gate.
4. Compute DemandScore.
5. Compute Feasibility.
6. Compute $CO2Saved_{kg}$.
7. Compute FinalScore.
8. Sort candidates descending by FinalScore.
9. Publish ranked list with diagnostics: company, score, feasibility, CO2, and priority.

## Customer-Facing Explanation
Use this model as a transparent decision engine rather than a black box.

### Simple Narrative for Customers
"We rank each backhaul option using three questions:"
1. Is there credible demand at this location?
2. Can we execute the pickup with minimal route disruption?
3. How much CO2 can we avoid if we run this backhaul?

"Only compatible freight is considered. Then we prioritize opportunities that are both operationally feasible and environmentally high-impact."

### Customer-Friendly Formula View
Present the scoring logic in one line:
$$
OpportunityScore = Demand \times Feasibility + SustainabilityReward
$$

Where:
1. Demand comes from facility scale plus validated market signals.
2. Feasibility comes from detour, capacity fit, and charging convenience.
3. SustainabilityReward is proportional to avoided CO2 emissions.

### KPI Dashboard Suggestions
For each account or route option, show:
1. Opportunity Score
2. Feasibility score
3. Estimated CO2 saved (kg)
4. Detour minutes
5. Priority band
6. Compatibility status

### Recommended Sales/Operations Views
1. Top-N ranked opportunities for current planning horizon
2. "Fast wins" view: high feasibility and low detour
3. "Impact wins" view: highest CO2 reduction
4. "Blocked" view: incompatible or failed feasibility threshold

### Trust and Transparency Notes
When presenting to customers, explicitly communicate:
1. What data fields are used
2. Which constraints are hard gates
3. Why an option scored lower than another
4. That score is decision support and can be combined with planner judgment

## Implementation Traceability
Metric implementation is in [src/rank_metrics.py](src/rank_metrics.py).
Input schema is in [data/backhaul_candidates.csv](data/backhaul_candidates.csv).

This spec is intentionally equation-first so product, operations, and customers can read the same scoring logic consistently.
