import { useEffect, useMemo, useRef, useState } from "react";
import { MapContainer, TileLayer, Polyline, Polygon, CircleMarker, Marker, Tooltip, Popup, useMap } from "react-leaflet";
import L from "leaflet";
import "leaflet/dist/leaflet.css";
import { CORRIDOR_LINE, CORRIDOR_POLYGON, STOCKHOLM, GOTHENBURG } from "@/data/warehouses";
import { useTheme } from "@/hooks/use-theme";

// Patch: react-leaflet + React 19 strict mode double-initializes the map.
// React 19's callback refs fire: node → null → node, creating two L.Map
// instances on the same container. The old map's drag handler fires on a
// detached pane and throws. We solve this in two parts:
//
// 1. _initContainer patch: when a second map is created on the same container,
//    properly remove() the old map (via prototype, bypassing instance no-op)
//    so its event handlers are cleaned up. Then clear the container.
//
// 2. Instance map.remove = no-op (set in ref callback below): prevents
//    react-leaflet's effect cleanup from destroying the LIVE map's panes
//    and handlers during the strict-mode cleanup/re-run cycle.
const _containerToMap = new WeakMap<HTMLElement, L.Map>();
const origInitContainer = (L.Map.prototype as any)._initContainer;
(L.Map.prototype as any)._initContainer = function (id: any) {
  const container = typeof id === "string" ? document.getElementById(id) : id;
  if (container && (container as any)._leaflet_id) {
    // Properly remove the OLD map instance (bypass instance no-op via prototype)
    const oldMap = _containerToMap.get(container);
    if (oldMap) {
      try { L.Map.prototype.remove.call(oldMap); } catch (_) { /* best effort */ }
      _containerToMap.delete(container);
    }
    // Belt-and-suspenders: clear any remaining state
    while (container.firstChild) container.removeChild(container.firstChild);
    delete (container as any)._leaflet_id;
    delete (container as any)._leaflet_events;
    delete (container as any)._leaflet_events_count;
  }
  const result = origInitContainer.call(this, id);
  if (container) _containerToMap.set(container, this);
  return result;
};

export type MapItem = {
  id: string;
  name: string;
  city: string;
  fitScore: number;
  lat: number;
  lng: number;
  description?: string;
  detourMin?: number;
  priority?: "HIGH" | "MEDIUM" | "LOW" | "INCOMPATIBLE";
  lanePriceEur?: number;
};

function FlyTo({ target, zoom = 10 }: { target: [number, number] | null; zoom?: number }) {
  const map = useMap();
  useEffect(() => {
    if (target) map.flyTo(target, zoom, { duration: 0.6 });
  }, [target, zoom, map]);
  return null;
}

function CityLabel({ pos, label, align = "right", isDark }: { pos: [number, number]; label: string; align?: "left" | "right"; isDark: boolean }) {
  const map = useMap();
  useEffect(() => {
    const dot = isDark
      ? `background:#7CFF7C;box-shadow:0 0 6px #7CFF7C;`
      : `background:#0E1A0E;`;
    const chip = isDark
      ? `color:#E6F4E6;background:#131814;border:1px solid #2a3a2a;`
      : `color:#0E1A0E;background:#fff;border:1px solid #0E1A0E;`;
    const icon = L.divIcon({
      className: "",
      html: `<div style="display:flex;align-items:center;gap:6px;${align === "left" ? "flex-direction:row-reverse;" : ""}">
        <div style="width:8px;height:8px;${dot}"></div>
        <div style="font:500 10px/1 'Helvetica Neue',sans-serif;letter-spacing:0.12em;text-transform:uppercase;padding:4px 7px;white-space:nowrap;${chip}">${label}</div>
      </div>`,
      iconSize: [0, 0],
      iconAnchor: [align === "left" ? -10 : 10, 4],
    });
    const marker = L.marker(pos, { icon, interactive: false }).addTo(map);
    return () => { marker.remove(); };
  }, [map, pos, label, align, isDark]);
  return null;
}

// Project point P onto segment AB; return projected point + parameter t in [0,1]
function projectOnSegment(p: [number, number], a: [number, number], b: [number, number]): { point: [number, number]; t: number; dist2: number } {
  const [px, py] = [p[1], p[0]];
  const [ax, ay] = [a[1], a[0]];
  const [bx, by] = [b[1], b[0]];
  const dx = bx - ax;
  const dy = by - ay;
  const len2 = dx * dx + dy * dy || 1e-9;
  let t = ((px - ax) * dx + (py - ay) * dy) / len2;
  t = Math.max(0, Math.min(1, t));
  const x = ax + t * dx;
  const y = ay + t * dy;
  const ddx = px - x;
  const ddy = py - y;
  return { point: [y, x], t, dist2: ddx * ddx + ddy * ddy };
}

function nearestOnCorridor(p: [number, number]): { point: [number, number]; segIndex: number } {
  let best = { point: CORRIDOR_LINE[0], segIndex: 0, dist2: Infinity };
  for (let i = 0; i < CORRIDOR_LINE.length - 1; i++) {
    const r = projectOnSegment(p, CORRIDOR_LINE[i], CORRIDOR_LINE[i + 1]);
    if (r.dist2 < best.dist2) best = { point: r.point, segIndex: i, dist2: r.dist2 };
  }
  return { point: best.point, segIndex: best.segIndex };
}

// Haversine distance in km between two [lat,lng] points
function haversineKm(a: [number, number], b: [number, number]): number {
  const R = 6371;
  const toRad = (d: number) => (d * Math.PI) / 180;
  const dLat = toRad(b[0] - a[0]);
  const dLng = toRad(b[1] - a[1]);
  const lat1 = toRad(a[0]);
  const lat2 = toRad(b[0]);
  const h =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(lat1) * Math.cos(lat2) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.sqrt(h));
}

export function CorridorMap({
  items,
  selectedId,
  hoveredId,
  flyToId,
  onSelect,
}: {
  items: MapItem[];
  selectedId: string | null;
  hoveredId: string | null;
  flyToId: string | null;
  onSelect: (id: string) => void;
}) {
  const { isDark } = useTheme();
  const center: [number, number] = [58.5, 15.0];
  const selected = useMemo(() => items.find((x) => x.id === selectedId) ?? null, [selectedId, items]);
  const flyTarget = useMemo(() => {
    const w = items.find((x) => x.id === flyToId);
    return w ? ([w.lat, w.lng] as [number, number]) : null;
  }, [flyToId, items]);

  // Pre-compute connection (anchor on route + km) for every warehouse
  const allConnections = useMemo(() => {
    return items.map((w) => {
      const { point, segIndex } = nearestOnCorridor([w.lat, w.lng]);
      const km = haversineKm([w.lat, w.lng], point);
      return { id: w.id, anchor: point, segIndex, km, lat: w.lat, lng: w.lng };
    });
  }, [items]);

  const selectedConnection = useMemo(() => {
    if (!selected) return null;
    const c = allConnections.find((x) => x.id === selected.id);
    if (!c) return null;
    return {
      connector: [[selected.lat, selected.lng], c.anchor] as [number, number][],
      segment: [CORRIDOR_LINE[c.segIndex], CORRIDOR_LINE[c.segIndex + 1]] as [number, number][],
      anchor: c.anchor,
      km: c.km,
    };
  }, [selected, allConnections]);

  const mapRef = useRef<L.Map | null>(null);

  // Theme-aware palette
  const p = isDark
    ? {
        bg: "#0B0F0B",
        tilesNo: "https://{s}.basemaps.cartocdn.com/dark_nolabels/{z}/{x}/{y}{r}.png",
        tilesLabels: "https://{s}.basemaps.cartocdn.com/dark_only_labels/{z}/{x}/{y}{r}.png",
        tilesLabelsOpacity: 0.55,
        route: "#7CFF7C",
        routeOpacity: 1,
        zoneStroke: "#7CFF7C",
        zoneStrokeOpacity: 0.35,
        zoneFill: "#7CFF7C",
        zoneFillOpacity: 0.05,
        anchorFill: "#0B0F0B",
        popupTitle: "#E6F4E6",
        popupSub: "#9ec99e",
        high: { fill: "#7CFF7C", text: "#0B0F0B", ring: "rgba(124,255,124,0.35)" },
        med:  { fill: "#3a5a3a", text: "#E6F4E6", ring: "rgba(124,255,124,0.18)" },
        low:  { fill: "#1f2620", text: "#7a8a7a", ring: "rgba(255,255,255,0.06)" },
        markerBorder: "rgba(11,15,11,0.9)",
      }
    : {
        bg: "#EBEBEB",
        tilesNo: "https://{s}.basemaps.cartocdn.com/light_nolabels/{z}/{x}/{y}{r}.png",
        tilesLabels: "https://{s}.basemaps.cartocdn.com/light_only_labels/{z}/{x}/{y}{r}.png",
        tilesLabelsOpacity: 0.7,
        route: "#0E1A0E",
        routeOpacity: 0.95,
        zoneStroke: "#1A2F1A",
        zoneStrokeOpacity: 0.7,
        zoneFill: "#1A2F1A",
        zoneFillOpacity: 0.08,
        anchorFill: "#FFFFFF",
        popupTitle: "#0E1A0E",
        popupSub: "#4A4A4A",
        high: { fill: "#1A2F1A", text: "#C8E6C9", ring: "rgba(26,47,26,0.2)" },
        med:  { fill: "#C8E6C9", text: "#0E1A0E", ring: "rgba(26,47,26,0.12)" },
        low:  { fill: "#FFFFFF", text: "#6B6B6B", ring: "rgba(14,26,14,0.08)" },
        markerBorder: "#0E1A0E",
      };

  // Distinct colors for detour routes — readable on both light/dark tiles
  const DETOUR_COLORS = isDark
    ? ["#FF6B6B", "#4ECDC4", "#FFD93D", "#6C5CE7", "#FF8A5C", "#00CEC9", "#E056A0", "#74B9FF"]
    : ["#E74C3C", "#00897B", "#F57F17", "#5E35B1", "#E65100", "#00838F", "#AD1457", "#1565C0"];

  function tier(score: number) {
    if (score >= 80) return p.high;
    if (score >= 50) return p.med;
    return p.low;
  }

  function fitIcon(score: number, state: "default" | "hover" | "selected", lanePriceEur?: number) {
    const t = tier(score);
    const size = state === "selected" ? 38 : state === "hover" ? 34 : 30;
    const borderW = state === "selected" ? 2 : 1;
    const ringW = state === "selected" ? 10 : state === "hover" ? 6 : 0;
    const priceLabel = lanePriceEur != null ? `€${Math.round(lanePriceEur).toLocaleString()}` : "";
    const totalW = priceLabel ? size + 50 : size;
    return L.divIcon({
      className: "einride-fit-marker",
      html: `<div style="position:relative;display:flex;align-items:center;gap:4px;width:${totalW}px;height:${size}px;">
        ${ringW ? `<div style="position:absolute;inset:${-ringW}px ${priceLabel ? "auto" : `${-ringW}px`} ${-ringW}px ${-ringW}px;width:${size + ringW * 2}px;height:${size + ringW * 2}px;border-radius:9999px;background:${t.ring};"></div>` : ""}
        <div style="position:relative;flex-shrink:0;width:${size}px;height:${size}px;border-radius:9999px;background:${t.fill};color:${t.text};border:${borderW}px solid ${p.markerBorder};display:flex;align-items:center;justify-content:center;font:600 ${size >= 34 ? 13 : 12}px/1 'Helvetica Neue',sans-serif;letter-spacing:-0.01em;${state === "selected" ? "box-shadow:0 0 0 1px " + p.route + ";" : ""}">${score}</div>
        ${priceLabel ? `<div style="font:600 11px/1 'Helvetica Neue',sans-serif;color:${t.text};background:${t.fill};border:${borderW}px solid ${p.markerBorder};border-radius:4px;padding:2px 5px;white-space:nowrap;">${priceLabel}</div>` : ""}
      </div>`,
      iconSize: [totalW, size],
      iconAnchor: [size / 2, size / 2],
    });
  }


  return (
    <div className="relative h-full w-full">
      <MapContainer
        ref={(m) => {
          if (m) {
            mapRef.current = m;
            // No-op instance remove: prevents react-leaflet's effect cleanup from
            // destroying panes/handlers during the strict-mode cycle. The _initContainer
            // patch above uses L.Map.prototype.remove (the real one) when needed.
            (m as any).remove = () => m;
          }
        }}
        center={center}
        zoom={7}
        scrollWheelZoom
        dragging
        zoomControl={false}
        className="h-full w-full"
        style={{ background: p.bg }}
      >
        <TileLayer
          key={`base-${isDark ? "d" : "l"}`}
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> &copy; <a href="https://carto.com/">CARTO</a>'
          url={p.tilesNo}
        />
        <TileLayer
          key={`labels-${isDark ? "d" : "l"}`}
          url={p.tilesLabels}
          opacity={p.tilesLabelsOpacity}
        />

        {/* Main route — base + animated flow overlay */}
        <Polyline positions={CORRIDOR_LINE} pathOptions={{ color: p.route, weight: 3, opacity: p.routeOpacity }} />
        <Polyline
          positions={CORRIDOR_LINE}
          pathOptions={{ color: p.route, weight: 3, opacity: 0.9, dashArray: "2 14", lineCap: "round", className: "einride-route-flow" }}
        />

        {/* Subtle connection lines for ALL warehouses (route → warehouse) */}
        {allConnections.map((c) => {
          const isSel = c.id === selectedId;
          const isHov = c.id === hoveredId;
          if (isSel) return null; // selected one is drawn with stronger style below
          const dim = hoveredId && !isHov;
          return (
            <Polyline
              key={`conn-${c.id}`}
              positions={[[c.lat, c.lng], c.anchor]}
              pathOptions={{
                color: p.route,
                weight: isHov ? 1.5 : 1,
                opacity: isHov ? 0.9 : dim ? 0.12 : 0.35,
                dashArray: isHov ? undefined : "2 4",
                lineCap: "butt",
              }}
              interactive={false}
            />
          );
        })}

        {/* Highlighted segment near selected warehouse */}
        {selectedConnection && (
          <Polyline
            positions={selectedConnection.segment}
            pathOptions={{ color: p.route, weight: 6, opacity: 0.9, lineCap: "butt" }}
          />
        )}

        {/* Selected connector line: route → warehouse (strong) */}
        {selectedConnection && (
          <Polyline
            positions={selectedConnection.connector}
            pathOptions={{ color: p.route, weight: 2, opacity: 1, dashArray: "3 4" }}
          />
        )}

        {/* Anchor dot on the route for selected warehouse */}
        {selectedConnection && (
          <CircleMarker
            center={selectedConnection.anchor}
            radius={3}
            pathOptions={{ color: p.route, weight: 1.5, fillColor: p.anchorFill, fillOpacity: 1 }}
            interactive={false}
          />
        )}

        {/* Detour route polylines (Stockholm → candidate → Gothenburg) — color-coded */}
        {(() => {
          // Build stable color assignment for visible detour items
          const visibleDetours = items.filter(
            (w) => w.priority !== "INCOMPATIBLE" && (w.priority === "HIGH" || w.id === selectedId || w.id === hoveredId),
          );
          const colorMap = new Map<string, string>();
          visibleDetours.forEach((w, i) => {
            colorMap.set(w.id, DETOUR_COLORS[i % DETOUR_COLORS.length]);
          });

          return items.map((w) => {
            if (w.priority !== "HIGH" && w.id !== selectedId && w.id !== hoveredId) return null;
            if (w.priority === "INCOMPATIBLE") return null;
            const isSel = w.id === selectedId;
            const isHov = w.id === hoveredId;
            const dim = (selectedId || hoveredId) && !isSel && !isHov;
            const color = colorMap.get(w.id) ?? DETOUR_COLORS[0];
            const positions: [number, number][] = [STOCKHOLM, [w.lat, w.lng], GOTHENBURG];
            return (
              <Polyline
                key={`detour-${w.id}`}
                positions={positions}
                pathOptions={{
                  color,
                  weight: isSel ? 5 : isHov ? 4 : 3,
                  opacity: isSel ? 0.95 : isHov ? 0.85 : dim ? 0.15 : 0.6,
                  dashArray: isSel ? undefined : "6 6",
                  lineCap: "round",
                }}
                interactive={false}
              />
            );
          });
        })()}

        {/* Distance label near hovered or selected warehouse */}
        {(() => {
          const targetId = selectedId ?? hoveredId;
          if (!targetId) return null;
          const c = allConnections.find((x) => x.id === targetId);
          if (!c) return null;
          const item = items.find((x) => x.id === targetId);
          const midLat = (c.lat + c.anchor[0]) / 2;
          const midLng = (c.lng + c.anchor[1]) / 2;
          const km = Math.round(c.km);
          const detourMin = item?.detourMin;
          const text =
            detourMin != null
              ? `+${detourMin.toFixed(1)} MIN · +${km} KM`
              : `+${km} KM detour`;
          const chip = isDark
            ? `color:${p.popupTitle};background:#131814;border:1px solid #2a3a2a;`
            : `color:${p.popupTitle};background:#fff;border:1px solid ${p.markerBorder};`;
          const icon = L.divIcon({
            className: "",
            html: `<div style="font:600 10px/1 'Helvetica Neue',sans-serif;letter-spacing:0.08em;text-transform:uppercase;padding:3px 6px;white-space:nowrap;${chip}">${text}</div>`,
            iconSize: [0, 0],
            iconAnchor: [0, 0],
          });
          return <Marker position={[midLat, midLng]} icon={icon} interactive={false} />;
        })()}


        {/* Endpoints */}
        <CityLabel pos={STOCKHOLM} label="Stockholm" align="left" isDark={isDark} />
        <CityLabel pos={GOTHENBURG} label="Gothenburg" align="right" isDark={isDark} />

        {/* Fit Score Markers */}
        {items.map((w) => {
          const isSel = w.id === selectedId;
          const isHov = w.id === hoveredId;
          const state: "default" | "hover" | "selected" = isSel ? "selected" : isHov ? "hover" : "default";
          return (
            <Marker
              key={w.id}
              position={[w.lat, w.lng]}
              icon={fitIcon(w.fitScore, state, w.lanePriceEur)}
              zIndexOffset={isSel ? 1000 : isHov ? 500 : 0}
              eventHandlers={{ click: () => onSelect(w.id) }}
            >
              {isSel ? (
                <Popup closeButton={false} autoPan offset={[0, -14]} className="einride-popup">
                  <div style={{ font: "500 12px/1.5 'Helvetica Neue',sans-serif", color: p.popupTitle, minWidth: 200 }}>
                    <div style={{ display: "flex", alignItems: "center", justifyContent: "space-between", gap: 8 }}>
                      <div style={{ fontSize: 10, letterSpacing: "0.12em", textTransform: "uppercase", color: p.popupSub }}>
                        {w.city}
                      </div>
                      <div style={{ fontSize: 10, letterSpacing: "0.12em", textTransform: "uppercase", color: p.popupSub }}>
                        Fit · <span style={{ color: p.popupTitle, fontWeight: 600 }}>{w.fitScore}</span>
                        {selectedConnection && (
                          <> &nbsp;·&nbsp; +{Math.round(selectedConnection.km)} km</>
                        )}
                      </div>
                    </div>
                    <div style={{ fontSize: 13, marginTop: 4, color: p.popupTitle, fontWeight: 500 }}>{w.name}</div>
                    {w.description && (
                      <div style={{ fontSize: 11, marginTop: 6, color: p.popupSub, lineHeight: 1.5 }}>{w.description}</div>
                    )}
                  </div>
                </Popup>
              ) : (
                <Tooltip direction="top" offset={[0, -16]} opacity={1} className="einride-tooltip">
                  <div style={{ font: "500 11px/1.4 'Helvetica Neue',sans-serif" }}>
                    <div style={{ fontSize: 12, color: p.popupTitle }}>{w.name}</div>
                    <div style={{ fontSize: 10, color: p.popupSub, textTransform: "uppercase", letterSpacing: "0.1em", marginTop: 2 }}>
                      {w.city} · Fit {w.fitScore}
                    </div>
                  </div>
                </Tooltip>
              )}
            </Marker>
          );
        })}

        <FlyTo target={flyTarget} zoom={9} />
      </MapContainer>

      {/* Legend — system panel */}
      <div className="absolute bottom-4 left-4 z-[1000] border border-border bg-panel/95 px-3 py-2 text-[10px] uppercase tracking-[0.12em] text-foreground backdrop-blur">
        <div className="flex items-center gap-2">
          <span className="inline-block h-[2px] w-4 bg-primary" />
          E4 / E20 corridor
        </div>
        <div className="mt-2 border-t border-border pt-1.5 text-foreground">Fit score</div>
        <div className="mt-1 flex items-center gap-2">
          <span className="inline-block h-3 w-3 rounded-full" style={{ background: p.high.fill, border: `1px solid ${p.markerBorder}` }} />
          High · 80–100
        </div>
        <div className="mt-1 flex items-center gap-2">
          <span className="inline-block h-3 w-3 rounded-full" style={{ background: p.med.fill, border: `1px solid ${p.markerBorder}` }} />
          Medium · 50–79
        </div>
        <div className="mt-1 flex items-center gap-2">
          <span className="inline-block h-3 w-3 rounded-full" style={{ background: p.low.fill, border: `1px solid ${p.markerBorder}` }} />
          Low · &lt;50
        </div>
      </div>

      {/* Live status overlay */}
      <div className="absolute right-4 top-4 z-[1000] flex items-center gap-2 border border-border bg-panel/95 px-3 py-1.5 text-[10px] uppercase tracking-[0.12em] text-foreground backdrop-blur">
        <span className="live-dot" />
        Live · {items.length} signals
      </div>
    </div>
  );
}
