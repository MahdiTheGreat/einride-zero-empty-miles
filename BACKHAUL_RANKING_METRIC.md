# Backhaul Route Ranking Metric

## Purpose
This document defines the updated scoring metric used to rank candidate backhaul opportunities. It is aligned with the implementation in [src/rank_metrics.py](src/rank_metrics.py) and the input data schema in [data/backhaul_candidates.csv](data/backhaul_candidates.csv).

The final result emphasizes three main pillars:
1. Reliability
2. Feasibility
3. Sustainability

Industry freight propensity (SNI prior) remains a multiplier that nudges the ranking toward more likely freight-heavy sectors.

## Data Inputs
From [data/backhaul_candidates.csv](data/backhaul_candidates.csv), the metric consumes:
1. Company identity and context
- company
- facility_area_m2
- charging_node

2. Operational fit proxies
- detour_min
- volume_weight

3. Industry prior
- sni_code (mapped to sni_weight)

Field ignored by design:
- score

## Variable Construction
The loader in [src/rank_metrics.py](src/rank_metrics.py) builds model variables as follows.

1. Route match from detour
$$
RouteMatch = \max\left(0, 1 - \frac{detour\_min}{60}\right)
$$

2. Capacity fit
$$
CapacityFit = 0.5 \cdot \min\left(1, \frac{facility\_area\_m2}{50000}\right) + 0.3 \cdot SNIWeight + 0.2 \cdot \min\left(1, \frac{closed\_deals}{5}\right)
$$

3. Estimated load in tons
$$
WeightTons = \max\left(4, \min\left(24, \frac{facility\_area\_m2}{4000}\right)\right) \cdot \max(0.4, SNIWeight)
$$

4. Detour in miles
$$
DetourMiles = 0.62 \cdot detour\_min
$$

5. Structural demand proxy
$$
ReliabilityArea = \min\left(1, \frac{facility\_area\_m2}{50000}\right)
$$

## Signal Quality Layer
Each signal is weighted by a reliability multiplier:
1. Reliability: official=1.0, rumor=0.5

For each signal $i$:
$$
Signal_i = 10 \cdot Reliability_i
$$

Demand score:
$$
DemandScore = \sum_i Signal_i + ReliabilityArea
$$

## SNI Industry Weight Layer
SNI division weights are taken from [src/scrape.py](src/scrape.py), then applied in [src/rank_metrics.py](src/rank_metrics.py).

Let `division` be the 2-digit part of `sni_code`:
$$
division = \text{first two digits of } sni\_code
$$

Weight lookup:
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

Interpretation:
1. Logistics-heavy sectors are boosted.
2. Lower-likelihood sectors are down-weighted.
3. Unknown SNI remains scoreable via neutral fallback.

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
CO2Saved_{kg} = \frac{DetourMiles \cdot WeightTons \cdot 139.0}{1000}
$$

This captures decarbonization impact for each potential backhaul.

## Final Ranking Metric
$$
Reliability = 0.7 \cdot \min\left(1, \frac{closed\_deals}{10}\right) + 0.3 \cdot \min\left(1, \frac{facility\_area\_m2}{50000}\right)
$$

$$
Feasibility = \text{route match, capacity fit, and charging bonus}
$$

$$
Sustainability = \min\left(1, \frac{CO2Saved_{kg}}{20}\right)
$$

$$
CoreScore = 0.40 \cdot Reliability + 0.35 \cdot Feasibility + 0.25 \cdot Sustainability
$$

$$
RawScore = 100 \cdot CoreScore \cdot SNIWeight
$$

$$
FinalScore = \text{min-max normalization of RawScore across all candidates}
$$

Priority tiers:
1. HIGH if $FinalScore \geq 70$
2. MEDIUM if $40 \leq FinalScore < 70$
3. LOW if $FinalScore < 40$

Reason for multiplying by `100`:
1. It makes scores easier to read in business dashboards.
2. It does not change rank ordering by itself; it only rescales.

## End-to-End Ranking Procedure
1. Load rows from [data/backhaul_candidates.csv](data/backhaul_candidates.csv).
2. Derive modeling variables (RouteMatch, CapacityFit, WeightTons, DetourMiles, AreaBonus).
3. Compute Reliability, Feasibility, and Sustainability.
4. Compute `SNIWeight` from `sni_code`.
5. Compute RawScore.
6. Normalize RawScore across the full candidate set.
7. Assign priority from the normalized final score.
8. Sort candidates descending by FinalScore.
9. Publish ranked list with diagnostics: company, score, feasibility, SNI weight, CO2, and priority.

## Customer-Facing Explanation
Use this model as a transparent decision engine rather than a black box.

### Simple Narrative for Customers
"We rank each backhaul option using three questions:"
1. Is the opportunity reliable enough to trust?
2. Can we execute the pickup with minimal route disruption?
3. How much CO2 can we avoid if we run this backhaul?

"We prioritize opportunities that are both operationally feasible and environmentally high-impact."

### Customer-Friendly Formula View
Present the scoring logic in one line:
$$
OpportunityScore = Reliability + Feasibility + SustainabilityReward
$$

Where:
1. Reliability comes from closed deals and facility scale.
2. Feasibility comes from detour, capacity fit, and charging convenience.
3. SustainabilityReward is proportional to avoided CO2 emissions.

### KPI Dashboard Suggestions
For each account or route option, show:
1. Opportunity Score
2. Reliability score
3. Feasibility score
4. Estimated CO2 saved (kg)
5. Detour minutes
6. Priority band

### Recommended Sales/Operations Views
1. Top-N ranked opportunities for current planning horizon
2. "Fast wins" view: high feasibility and low detour
3. "Impact wins" view: highest CO2 reduction
4. "Blocked" view: failed feasibility threshold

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
