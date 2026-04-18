import { createFileRoute, Link } from "@tanstack/react-router";
import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { CompanyCardExpandable } from "@/components/CompanyCardExpandable";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Slider } from "@/components/ui/slider";
import { Button } from "@/components/ui/button";
import { ArrowLeft, ArrowRight, Search } from "lucide-react";
import { apiSearch } from "@/lib/api";
import { candidateToCompany, type Company } from "@/lib/types";
import type { MapItem } from "@/components/CorridorMap";
import {
  ResizablePanelGroup,
  ResizablePanel,
  ResizableHandle,
} from "@/components/ui/resizable";
import { cn } from "@/lib/utils";

const CorridorMap = lazy(() =>
  import("@/components/CorridorMap").then((m) => ({ default: m.CorridorMap })),
);

type SearchParams = {
  from: string;
  to: string;
  date: string;
  truckType: string;
  capacity: string;
};

export const Route = createFileRoute("/results")({
  validateSearch: (s: Record<string, unknown>): SearchParams => ({
    from: String(s.from ?? "Gothenburg"),
    to: String(s.to ?? "Stockholm"),
    date: String(s.date ?? ""),
    truckType: String(s.truckType ?? "Electric — Class 8"),
    capacity: String(s.capacity ?? "33 pallets"),
  }),
  head: () => ({
    meta: [
      { title: "Results — Backhaul Copilot" },
      { name: "description", content: "Ranked backhaul opportunities along your return route." },
    ],
  }),
  component: ResultsPage,
});

const selectClass =
  "h-9 rounded-full border border-border bg-secondary/60 px-4 text-[13px] focus:ring-2 focus:ring-primary/20 focus:border-primary/60";

function ResultsPage() {
  const params = Route.useSearch();
  const [loading, setLoading] = useState(true);
  const [companies, setCompanies] = useState<Company[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [industry, setIndustry] = useState("all");
  const [eco, setEco] = useState("all");
  const [location, setLocation] = useState("all");
  const [minScore, setMinScore] = useState([50]);
  const [expandedId, setExpandedId] = useState<string | null>(null);
  const [hoveredId, setHoveredId] = useState<string | null>(null);
  const [flyToId, setFlyToId] = useState<string | null>(null);
  const [mounted, setMounted] = useState(false);

  const [headerCollapsed, setHeaderCollapsed] = useState(false);
  const lastScrollTop = useRef(0);

  useEffect(() => { setMounted(true); }, []);

  const handleListScroll = useCallback((e: React.UIEvent<HTMLDivElement>) => {
    const scrollTop = e.currentTarget.scrollTop;
    const delta = scrollTop - lastScrollTop.current;
    if (Math.abs(delta) < 8) return;
    if (delta > 0 && scrollTop > 60) {
      setHeaderCollapsed(true);
    } else if (delta < 0) {
      setHeaderCollapsed(false);
    }
    lastScrollTop.current = scrollTop;
  }, []);

  // Fetch companies from backend
  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);

    apiSearch({
      from: params.from,
      to: params.to,
      date: params.date || new Date().toISOString().slice(0, 10),
      truck_type: params.truckType,
      capacity: params.capacity,
    })
      .then((res) => {
        if (cancelled) return;
        const mapped = res.candidates.map(candidateToCompany);
        setCompanies(mapped);
        setLoading(false);
      })
      .catch((err) => {
        if (cancelled) return;
        console.error("Search failed:", err);
        setError("Failed to load results. Is the backend running?");
        setLoading(false);
      });

    return () => { cancelled = true; };
  }, [params.from, params.to, params.date, params.truckType, params.capacity]);

  const filtered = useMemo(() => {
    return companies
      .filter((c) =>
        query
          ? `${c.name} ${c.industry} ${c.city}`.toLowerCase().includes(query.toLowerCase())
          : true,
      )
      .filter((c) => (industry === "all" ? true : c.industry === industry))
      .filter((c) => (eco === "all" ? true : c.sustainabilityRelevance === eco))
      .filter((c) => (location === "all" ? true : c.locationAlongRoute === location))
      .filter((c) => c.fitScore >= minScore[0])
      .sort((a, b) => b.fitScore - a.fitScore);
  }, [companies, query, industry, eco, location, minScore]);

  const industries = Array.from(new Set(companies.map((c) => c.industry)));

  const mapItems: MapItem[] = useMemo(() => {
    return filtered.map((c) => ({
      id: c.id,
      name: c.name,
      city: c.city,
      fitScore: c.fitScore,
      lat: c.lat,
      lng: c.lng,
      description: c.shortDescription,
      detourMin: c.detourMin,
      priority: c.rank.priority,
      lanePriceEur: c.lanePricing?.lane_price_eur,
    }));
  }, [filtered]);

  const toggleExpand = (id: string) => {
    setExpandedId((prev) => (prev === id ? null : id));
    setFlyToId(id);
  };

  const onMapSelect = (id: string) => {
    setExpandedId(id);
    setFlyToId(null);
    requestAnimationFrame(() => {
      const el = document.querySelector(`[data-card-id="${id}"]`);
      el?.scrollIntoView({ behavior: "smooth", block: "start" });
    });
  };

  const resetFilters = () => {
    setQuery("");
    setIndustry("all");
    setEco("all");
    setLocation("all");
    setMinScore([0]);
  };

  return (
    <div className="flex h-screen flex-col bg-background">
      <AppHeader />

      <ResizablePanelGroup
        orientation="horizontal"
        id="results-split"
        className="min-h-0 flex-1 overflow-hidden"
      >
        {/* LEFT — list panel */}
        <ResizablePanel defaultSize={60} minSize={28} className="!overflow-visible">
          <div className="flex h-full min-h-0 flex-col border-r border-border">
            {/* Collapsible header sections */}
            <div
              className={cn(
                "overflow-hidden transition-all duration-300 ease-in-out",
                headerCollapsed ? "max-h-0 opacity-0" : "opacity-100",
              )}
              style={{ maxHeight: headerCollapsed ? 0 : 500 }}
            >
              {/* Route overview panel */}
              <div className="border-b border-border bg-panel px-5 py-4">
                <div className="flex items-center justify-between">
                  <Link
                    to="/"
                    className="inline-flex items-center gap-1.5 text-[10px] uppercase tracking-[0.12em] text-muted-foreground hover:text-foreground"
                  >
                    <ArrowLeft className="h-3 w-3" strokeWidth={1.5} /> New search
                  </Link>
                  <div className="flex items-center gap-1.5 text-[10px] uppercase tracking-[0.12em] text-muted-foreground">
                    <span className="live-dot" /> Module · Backhaul Copilot
                  </div>
                </div>
                <div className="mt-3 label-eyebrow">Return route</div>
                <h1 className="mt-1 flex items-baseline gap-2 text-[20px] font-medium leading-tight tracking-tight">
                  <span>{params.from}</span>
                  <span className="text-primary">→</span>
                  <span>{params.to}</span>
                </h1>
                <div className="mt-2 flex flex-wrap items-center gap-x-3 gap-y-1 text-[10px] uppercase tracking-[0.12em] text-muted-foreground data-num">
                  <span>{params.date || "Any date"}</span>
                  <span className="text-border">·</span>
                  <span>{params.truckType}</span>
                  <span className="text-border">·</span>
                  <span>{params.capacity}</span>
                </div>
                <div className="mt-3 flex items-center gap-2 border border-primary bg-primary/10 px-3 py-1.5 text-[10px] uppercase tracking-[0.12em] text-primary">
                  <ArrowRight className="h-3 w-3" strokeWidth={1.5} />
                  <span className="data-num">
                    {loading ? "Analysing corridor…" : error ? "Error loading results" : `${filtered.length} opportunities detected`}
                  </span>
                </div>
              </div>

              {/* Filters */}
              <div className="space-y-4 border-b border-border bg-background px-5 py-4">
                <div className="relative">
                  <Search className="pointer-events-none absolute left-0 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" strokeWidth={1.5} />
                  <Input
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Search company, city or industry"
                    className="pl-6"
                  />
                </div>

                <div className="grid grid-cols-2 gap-x-6 gap-y-4 lg:grid-cols-4">
                  <div>
                    <div className="label-eyebrow mb-1">Industry</div>
                    <Select value={industry} onValueChange={setIndustry}>
                      <SelectTrigger className={selectClass}><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="all">All</SelectItem>
                        {industries.map((i) => <SelectItem key={i} value={i}>{i}</SelectItem>)}
                      </SelectContent>
                    </Select>
                  </div>
                  <div>
                    <div className="label-eyebrow mb-1">Sustainability</div>
                    <Select value={eco} onValueChange={setEco}>
                      <SelectTrigger className={selectClass}><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="all">Any</SelectItem>
                        <SelectItem value="High">High</SelectItem>
                        <SelectItem value="Medium">Medium</SelectItem>
                        <SelectItem value="Low">Low</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div>
                    <div className="label-eyebrow mb-1">Location</div>
                    <Select value={location} onValueChange={setLocation}>
                      <SelectTrigger className={selectClass}><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="all">Any</SelectItem>
                        <SelectItem value="Origin">Near origin</SelectItem>
                        <SelectItem value="Mid-corridor">Mid-corridor</SelectItem>
                        <SelectItem value="Destination">Near destination</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div>
                    <div className="mb-2 flex items-center justify-between">
                      <span className="label-eyebrow">Min fit score</span>
                      <span className="text-[12px] tabular-nums">{minScore[0]}</span>
                    </div>
                    <Slider value={minScore} onValueChange={setMinScore} max={100} step={5} />
                  </div>
                </div>
              </div>
            </div>

            {/* Compact sticky bar — visible when header is collapsed */}
            <div
              className={cn(
                "flex items-center justify-between border-b border-border bg-panel px-5 overflow-hidden transition-all duration-300 ease-in-out",
                headerCollapsed ? "max-h-12 py-2 opacity-100" : "max-h-0 py-0 opacity-0",
              )}
            >
              <div className="flex items-center gap-3">
                <Link
                  to="/"
                  className="inline-flex items-center gap-1 text-[10px] uppercase tracking-[0.12em] text-muted-foreground hover:text-foreground"
                >
                  <ArrowLeft className="h-3 w-3" strokeWidth={1.5} />
                </Link>
                <span className="text-[13px] font-medium tracking-tight">
                  {params.from} <span className="text-primary">→</span> {params.to}
                </span>
                <span className="text-[11px] text-muted-foreground data-num">
                  {filtered.length} results
                </span>
              </div>
              <Button
                variant="ghost"
                size="sm"
                className="h-7 gap-1.5 text-[11px]"
                onClick={() => setHeaderCollapsed(false)}
              >
                <Search className="h-3 w-3" strokeWidth={1.5} />
                Filters
              </Button>
            </div>

            {/* List */}
            <div
              className="min-h-0 flex-1 overflow-y-auto"
              onScroll={handleListScroll}
              onMouseLeave={() => setHoveredId(null)}
            >
              {loading ? (
                <div className="flex flex-col items-center justify-center py-20 text-muted-foreground">
                  <div className="flex gap-1">
                    <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-primary" />
                    <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-primary [animation-delay:120ms]" />
                    <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-primary [animation-delay:240ms]" />
                  </div>
                  <p className="mt-4 text-[11px] uppercase tracking-[0.12em]">Analysing corridor signals</p>
                </div>
              ) : error ? (
                <div className="px-6 py-16 text-center">
                  <div className="label-eyebrow text-destructive">Error</div>
                  <p className="mt-2 text-[13px] text-muted-foreground">{error}</p>
                  <Button variant="outline" className="mt-6" onClick={() => window.location.reload()}>
                    Retry
                  </Button>
                </div>
              ) : filtered.length === 0 ? (
                <div className="px-6 py-16 text-center">
                  <div className="label-eyebrow">No matches</div>
                  <p className="mt-2 text-[13px] text-muted-foreground">
                    Try lowering the minimum fit score or broadening filters.
                  </p>
                  <Button variant="outline" className="mt-6" onClick={resetFilters}>
                    Reset filters
                  </Button>
                </div>
              ) : (
                filtered.map((c) => (
                  <div key={c.id} data-card-id={c.id}>
                    <CompanyCardExpandable
                      company={c}
                      expanded={expandedId === c.id}
                      onToggle={() => toggleExpand(c.id)}
                      onHover={() => setHoveredId(c.id)}
                      active={expandedId === c.id || hoveredId === c.id}
                    />
                  </div>
                ))
              )}
            </div>
          </div>
        </ResizablePanel>

        <ResizableHandle className="w-px bg-border transition-colors hover:bg-foreground/40 data-[resize-handle-state=drag]:bg-primary data-[resize-handle-state=hover]:bg-foreground/40 after:w-2" />

        {/* RIGHT — map */}
        <ResizablePanel defaultSize={40} minSize={28}>
          <div className="relative h-full min-h-[400px]">
            {!mounted ? (
              <div className="flex h-full items-center justify-center bg-muted text-[11px] uppercase tracking-[0.12em] text-muted-foreground">
                Loading map…
              </div>
            ) : (
              <Suspense
                fallback={
                  <div className="flex h-full items-center justify-center bg-muted text-[11px] uppercase tracking-[0.12em] text-muted-foreground">
                    Loading map…
                  </div>
                }
              >
                <CorridorMap
                  items={mapItems}
                  selectedId={expandedId}
                  hoveredId={hoveredId}
                  flyToId={flyToId}
                  onSelect={onMapSelect}
                />
              </Suspense>
            )}
          </div>
        </ResizablePanel>
      </ResizablePanelGroup>
    </div>
  );
}
