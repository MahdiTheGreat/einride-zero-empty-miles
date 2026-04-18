"""Generate a Leaflet map visualising the top-5 backhaul candidates scored by BackhaulRanker."""

import json
import re
from pathlib import Path

from rank_metrics import BackhaulRanker, load_scraped_leads_from_csv

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
CSV_PATH = ROOT / "data" / "backhaul_candidates.csv"
DEBUG_MAP = ROOT / "debug_map.html"
OUT_MAP = ROOT / "scored_map.html"

# ---------------------------------------------------------------------------
# 1. Load & score
# ---------------------------------------------------------------------------
ranker = BackhaulRanker()
leads = load_scraped_leads_from_csv(CSV_PATH)
if not leads:
    raise SystemExit("No leads loaded – check CSV path")

results = []
for lead in leads:
    result = ranker.rank_lead(lead)
    # Attach lat/lon from CSV row (not in rank result)
    result["lat"] = None
    result["lon"] = None
    result["city"] = ""
    result["sni_code"] = ""
    result["facility_type"] = ""
    result["freight_type"] = ""
    result["charging_node"] = ""
    result["area_m2"] = lead.get("area_m2", 0)
    result["detour_miles"] = lead.get("detour_miles", 0)
    result["route_match_score"] = lead.get("route_match_score", 0)
    result["capacity_fit"] = lead.get("capacity_fit", 0)
    results.append(result)

# We need lat/lon from the CSV directly – re-read CSV for the geo columns
import csv

geo_lookup: dict[str, dict] = {}
with CSV_PATH.open(encoding="utf-8", newline="") as f:
    for row in csv.DictReader(f):
        geo_lookup[row["company"]] = row

for r in results:
    info = geo_lookup.get(r["company"], {})
    r["lat"] = float(info.get("lat", 0))
    r["lon"] = float(info.get("lon", 0))
    r["city"] = info.get("city", "")
    r["sni_code"] = info.get("sni_code", "")
    r["facility_type"] = info.get("facility_type", "")
    r["freight_type"] = info.get("freight_type", "")
    r["charging_node"] = info.get("charging_node", "")

# Sort descending, pick top 5 (score > 0 only)
ranked = sorted(
    [r for r in results if r["final_score"] > 0],
    key=lambda x: x["final_score"],
    reverse=True,
)
top5 = ranked[:5]

# ---------------------------------------------------------------------------
# 2. Extract route coordinates from existing debug_map.html
# ---------------------------------------------------------------------------
route_coords_js = "[]"
if DEBUG_MAP.exists():
    text = DEBUG_MAP.read_text(encoding="utf-8")
    m = re.search(r"const routeCoords = (\[.+?\]);", text, re.DOTALL)
    if m:
        route_coords_js = m.group(1)

# ---------------------------------------------------------------------------
# 3. Build the scored map HTML
# ---------------------------------------------------------------------------
# Radius: scale between 15 and 45 px proportional to final_score
max_score = top5[0]["final_score"] if top5 else 1
min_score = top5[-1]["final_score"] if top5 else 0


def blob_radius(score: float) -> int:
    if max_score == min_score:
        return 30
    return int(15 + 30 * (score - min_score) / (max_score - min_score))


markers_js = json.dumps(
    [
        {
            "lat": r["lat"],
            "lon": r["lon"],
            "company": r["company"],
            "city": r["city"],
            "rank": i + 1,
            "final_score": r["final_score"],
            "co2_saved_kg": r["co2_saved_kg"],
            "demand_points": r["demand_points"],
            "feasibility": r["feasibility"],
            "priority": r["priority"],
            "sni_code": r["sni_code"],
            "facility_type": r["facility_type"],
            "freight_type": r["freight_type"],
            "charging_node": r["charging_node"],
            "area_m2": r["area_m2"],
            "detour_miles": round(r["detour_miles"], 1),
            "route_match_score": round(r["route_match_score"], 2),
            "capacity_fit": r["capacity_fit"],
            "radius": blob_radius(r["final_score"]),
        }
        for i, r in enumerate(top5)
    ],
    indent=2,
)

html = f"""\
<!DOCTYPE html>
<html>
<head>
<meta charset="utf-8">
<title>Backhaul Scored Map — Top 5</title>
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
<script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
<style>
  body {{ margin: 0; font-family: system-ui, sans-serif; }}
  #map {{ height: 100vh; }}
  .popup-card {{ font-size: 13px; line-height: 1.5; min-width: 240px; }}
  .popup-card h3 {{ margin: 0 0 6px; font-size: 15px; }}
  .popup-card .badge {{
    display: inline-block; padding: 1px 8px; border-radius: 4px;
    font-weight: 700; font-size: 11px; color: #fff; margin-bottom: 6px;
  }}
  .popup-card .badge.HIGH   {{ background: #16a34a; }}
  .popup-card .badge.MEDIUM {{ background: #eab308; color: #000; }}
  .popup-card .badge.LOW    {{ background: #9ca3af; }}
  .popup-card table {{ border-collapse: collapse; width: 100%; }}
  .popup-card td {{ padding: 2px 6px; }}
  .popup-card td:first-child {{ font-weight: 600; color: #555; white-space: nowrap; }}
  .popup-card .section {{ font-weight: 700; color: #333; padding-top: 6px; }}
  .legend {{
    background: white; padding: 10px 14px; border-radius: 6px;
    box-shadow: 0 1px 4px rgba(0,0,0,.3); line-height: 1.8; font-size: 13px;
  }}
  .legend i {{
    width: 14px; height: 14px; display: inline-block; margin-right: 6px;
    border-radius: 50%; vertical-align: middle;
  }}
  .blob-label {{
    background: transparent; border: none; font-weight: 700;
    font-size: 12px; color: #1e293b; white-space: nowrap;
  }}
</style>
</head>
<body>
<div id="map"></div>
<script>
// --- DATA ---
const top5 = {markers_js};
const routeCoords = {route_coords_js};

// --- MAP ---
const map = L.map("map").setView([58.5, 14.5], 7);
L.tileLayer("https://{{s}}.basemaps.cartocdn.com/rastertiles/voyager/{{z}}/{{x}}/{{y}}@2x.png", {{
  attribution: "&copy; <a href='https://www.openstreetmap.org/copyright'>OpenStreetMap</a> &copy; <a href='https://carto.com/'>CARTO</a>",
  maxZoom: 20,
  subdomains: "abcd",
}}).addTo(map);

// Base route polyline
L.polyline(routeCoords, {{ color: "#2563eb", weight: 4, opacity: 0.6 }}).addTo(map);

// Endpoints
L.circleMarker([57.706, 11.97], {{
  radius: 7, color: "#111", fillColor: "#111", fillOpacity: 1, weight: 1.5,
}}).bindTooltip("Gothenburg (origin)", {{ permanent: false }}).addTo(map);

L.circleMarker([59.333, 18.065], {{
  radius: 7, color: "#111", fillColor: "#111", fillOpacity: 1, weight: 1.5,
}}).bindTooltip("Stockholm (dest)", {{ permanent: false }}).addTo(map);

// Colour palette for top 5
const palette = ["#16a34a", "#22d3ee", "#a855f7", "#f97316", "#ec4899"];

// Candidate blobs
const group = L.featureGroup();
top5.forEach((m, idx) => {{
  const color = palette[idx % palette.length];

  // Sized circle blob
  const circle = L.circle([m.lat, m.lon], {{
    radius: m.radius * 400,
    color: color,
    fillColor: color,
    fillOpacity: 0.35,
    weight: 2,
  }});

  // Popup with company info + score breakdown
  const popup = `
    <div class="popup-card">
      <h3>#${{m.rank}} ${{m.company}}</h3>
      <span class="badge ${{m.priority}}">${{m.priority}}</span>
      <table>
        <tr class="section"><td colspan="2">Company Info</td></tr>
        <tr><td>City</td><td>${{m.city}}</td></tr>
        <tr><td>SNI code</td><td>${{m.sni_code}}</td></tr>
        <tr><td>Facility</td><td>${{m.facility_type}}</td></tr>
        <tr><td>Freight</td><td>${{m.freight_type}}</td></tr>
        <tr><td>Charging</td><td>${{m.charging_node}}</td></tr>
        <tr><td>Area m\u00b2</td><td>${{m.area_m2}}</td></tr>
        <tr class="section"><td colspan="2">Score Components</td></tr>
        <tr><td>Final score</td><td><b>${{m.final_score}}</b></td></tr>
        <tr><td>Feasibility</td><td>${{m.feasibility}}</td></tr>
        <tr><td>Demand points</td><td>${{m.demand_points}}</td></tr>
        <tr><td>CO\u2082 saved (kg)</td><td>${{m.co2_saved_kg}}</td></tr>
        <tr><td>Route match</td><td>${{m.route_match_score}}</td></tr>
        <tr><td>Capacity fit</td><td>${{m.capacity_fit}}</td></tr>
        <tr><td>Detour (mi)</td><td>${{m.detour_miles}}</td></tr>
      </table>
    </div>`;
  circle.bindPopup(popup, {{ maxWidth: 360 }});
  circle.addTo(group);

  // Permanent label
  L.marker([m.lat, m.lon], {{
    icon: L.divIcon({{
      className: "blob-label",
      html: `<span style="color:${{color}}">#${{m.rank}} ${{m.company}}</span>`,
      iconAnchor: [0, -m.radius * 2],
    }}),
  }}).addTo(group);
}});
group.addTo(map);

// Legend
const legend = L.control({{ position: "bottomright" }});
legend.onAdd = function() {{
  const div = L.DomUtil.create("div", "legend");
  let rows = "<b>Top 5 Backhaul Candidates</b><br>";
  top5.forEach((m, idx) => {{
    rows += `<i style="background:${{palette[idx]}}"></i>#${{m.rank}} ${{m.company}} (${{m.final_score}})<br>`;
  }});
  rows += '<i style="background:#111"></i>Route endpoints';
  div.innerHTML = rows;
  return div;
}};
legend.addTo(map);

if (top5.length) {{
  map.fitBounds(group.getBounds().pad(0.15));
}}
</script>
</body>
</html>
"""

OUT_MAP.write_text(html, encoding="utf-8")
print(f"Wrote scored map to {OUT_MAP}")
print(f"\nTop 5 candidates:")
for i, r in enumerate(top5):
    print(f"  #{i+1} {r['company']:<25} score={r['final_score']:<8} priority={r['priority']}")
