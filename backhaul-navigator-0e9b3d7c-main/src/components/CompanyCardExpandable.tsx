import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  ArrowRight,
  Bookmark,
  BookmarkCheck,
  ChevronDown,
  ExternalLink,
} from "lucide-react";
import type { Company } from "@/lib/types";
import { isSaved, subscribe, toggleSaved } from "@/lib/store";
import { cn } from "@/lib/utils";
import { OutreachDialog } from "./OutreachDialog";

function locationLabel(loc: Company["locationAlongRoute"]) {
  return loc === "Origin" ? "Near origin" : loc === "Destination" ? "Near destination" : "Mid-corridor";
}

const PRIORITY_TONE: Record<
  Company["rank"]["priority"],
  { label: string; className: string }
> = {
  HIGH: { label: "High priority", className: "bg-[oklch(0.68_0.19_145)] text-white" },
  MEDIUM: { label: "Medium priority", className: "bg-[oklch(0.68_0.19_145)]/15 text-[oklch(0.42_0.14_145)] border border-[oklch(0.68_0.19_145)]/40" },
  LOW: { label: "Low priority", className: "bg-muted text-muted-foreground border border-border" },
  INCOMPATIBLE: { label: "Incompatible", className: "bg-destructive/10 text-destructive border border-destructive/30" },
};

function fitTone(score: number) {
  if (score >= 80)
    return {
      circle: "border-transparent bg-[oklch(0.68_0.19_145)] text-white",
      label: "text-white/80",
    };
  if (score >= 50)
    return {
      circle: "border-[oklch(0.68_0.19_145)]/40 bg-[oklch(0.68_0.19_145)]/15 text-[oklch(0.42_0.14_145)]",
      label: "text-[oklch(0.42_0.14_145)]/80",
    };
  return {
    circle: "border-border bg-muted text-muted-foreground",
    label: "text-muted-foreground",
  };
}

export function CompanyCardExpandable({
  company,
  expanded,
  onToggle,
  onHover,
  active,
}: {
  company: Company;
  expanded: boolean;
  onToggle: () => void;
  onHover?: () => void;
  active?: boolean;
}) {
  const [, force] = useState(0);
  useEffect(() => subscribe(() => force((n) => n + 1)), []);

  const [showOutreach, setShowOutreach] = useState(false);

  return (
    <div
      onMouseEnter={onHover}
      className={cn(
        "border-b border-border bg-background transition-colors",
        active && !expanded && "bg-panel",
        expanded && "bg-panel",
      )}
    >
      {/* Card header (clickable) */}
      <button
        onClick={onToggle}
        className="group block w-full px-5 py-5 text-left hover:bg-panel"
      >
        <div className="flex items-start gap-5">
          {/* Circular fit score */}
          {(() => {
            const tone = fitTone(company.fitScore);
            return (
              <div
                className={cn(
                  "flex h-14 w-14 shrink-0 flex-col items-center justify-center rounded-full border",
                  tone.circle,
                )}
              >
                <span className="data-num text-[18px] font-medium leading-none tracking-tight">
                  {company.fitScore}
                </span>
                <span
                  className={cn(
                    "mt-0.5 text-[8px] uppercase tracking-[0.14em]",
                    tone.label,
                  )}
                >
                  Fit
                </span>
              </div>
            );
          })()}

          <div className="min-w-0 flex-1">
            <div className="flex items-start justify-between gap-3">
              <div className="min-w-0 flex-1">
                <h3 className="truncate text-[16px] font-medium leading-tight tracking-tight text-foreground">
                  {company.name}
                </h3>
                <div className="mt-1.5 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-[12px] text-muted-foreground">
                  <span>{company.city}</span>
                  <span className="text-border">•</span>
                  <span>{company.industry}</span>
                  <span className="text-border">•</span>
                  <span className="uppercase tracking-[0.1em] text-[11px]">
                    {locationLabel(company.locationAlongRoute)}
                  </span>
                </div>
                <div className="mt-2 flex flex-wrap items-center gap-2">
                  {(() => {
                    const p: Company["rank"]["priority"] =
                      company.rank.priority === "INCOMPATIBLE"
                        ? "INCOMPATIBLE"
                        : company.fitScore >= 80
                          ? "HIGH"
                          : company.fitScore >= 50
                            ? "MEDIUM"
                            : "LOW";
                    return (
                      <span
                        className={cn(
                          "inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium uppercase tracking-[0.1em]",
                          PRIORITY_TONE[p].className,
                        )}
                      >
                        {PRIORITY_TONE[p].label}
                      </span>
                    );
                  })()}
                  <span className="text-[11px] uppercase tracking-[0.1em] text-muted-foreground data-num">
                    +{company.detourMin.toFixed(1)} min detour
                  </span>
                  {company.lanePricing && (
                    <span className="text-[11px] uppercase tracking-[0.1em] text-foreground data-num">
                      ~€{Math.round(company.lanePricing.lane_price_eur).toLocaleString()}
                    </span>
                  )}
                  {company.rank.co2_saved_kg > 0 && (
                    <span className="text-[11px] uppercase tracking-[0.1em] text-success data-num">
                      −{company.rank.co2_saved_kg.toFixed(0)} kg CO₂
                    </span>
                  )}
                </div>
                {company.sustainabilityRelevance === "High" && (
                  <div className="mt-1.5 text-[10px] uppercase tracking-[0.14em] text-success">
                    High Eco-fit
                  </div>
                )}
              </div>
              <ChevronDown
                className={cn(
                  "mt-1 h-4 w-4 shrink-0 text-muted-foreground transition-transform group-hover:text-foreground",
                  expanded && "rotate-180 text-foreground",
                )}
                strokeWidth={1.5}
              />
            </div>

            {!expanded && (
              <>
                <p className="mt-2.5 line-clamp-2 max-w-3xl text-[13px] leading-relaxed text-foreground/90">
                  {company.shortDescription}
                </p>
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {company.tags.slice(0, 4).map((t) => (
                    <span
                      key={t}
                      className="border border-border px-2 py-0.5 text-[10px] uppercase tracking-[0.1em] text-muted-foreground"
                    >
                      {t}
                    </span>
                  ))}
                </div>
              </>
            )}
          </div>
        </div>
      </button>

      {/* Expanded details */}
      {expanded && (
        <div className="border-t border-border bg-background px-6 pb-8 pt-6">
          {/* Save action */}
          <div className="flex items-center justify-between">
            <div className="flex flex-wrap gap-1">
              {company.tags.map((t) => (
                <span
                  key={t}
                  className="border border-border px-1.5 py-0.5 text-[10px] uppercase tracking-[0.08em] text-muted-foreground"
                >
                  {t}
                </span>
              ))}
            </div>
            <Button
              variant="outline"
              size="sm"
              onClick={(e) => {
                e.stopPropagation();
                toggleSaved(company.id);
              }}
            >
              {isSaved(company.id) ? (
                <BookmarkCheck className="h-4 w-4" strokeWidth={1.5} />
              ) : (
                <Bookmark className="h-4 w-4" strokeWidth={1.5} />
              )}
              {isSaved(company.id) ? "Saved" : "Save"}
            </Button>
          </div>

          {/* Backhaul score breakdown — port of rank_metrics.py output */}
          <div className="mt-6 border-y border-border py-5">
            <div className="flex items-center justify-between">
              <div className="label-eyebrow">Backhaul score breakdown</div>
              <div className="text-[10px] uppercase tracking-[0.1em] text-muted-foreground">
                final = demand × feasibility + CO₂/5
              </div>
            </div>
            <div className="mt-3 grid grid-cols-2 gap-x-6 gap-y-4 sm:grid-cols-4">
              <div>
                <div className="label-eyebrow">Final score</div>
                <div className="mt-1 text-[15px] font-medium text-foreground data-num">
                  {company.rank.final_score.toFixed(2)}
                </div>
              </div>
              <div>
                <div className="label-eyebrow">Feasibility</div>
                <div className="mt-1 text-[15px] font-medium text-foreground data-num">
                  {company.rank.feasibility.toFixed(2)}
                </div>
              </div>
              <div>
                <div className="label-eyebrow">Demand</div>
                <div className="mt-1 text-[15px] font-medium text-foreground data-num">
                  {company.rank.demand_points.toFixed(1)}
                </div>
              </div>
              <div>
                <div className="label-eyebrow">CO₂ saved</div>
                <div className="mt-1 text-[15px] font-medium text-success data-num">
                  {company.rank.co2_saved_kg.toFixed(1)} kg
                </div>
              </div>
            </div>
            <div className="mt-4 grid grid-cols-2 gap-x-6 gap-y-2 text-[11px] text-muted-foreground sm:grid-cols-4">
              <div>
                <span className="label-eyebrow">Detour</span>
                <div className="mt-0.5 text-[12px] text-foreground data-num">
                  +{company.detourMin.toFixed(1)} min
                </div>
              </div>
              <div>
                <span className="label-eyebrow">Est. revenue</span>
                <div className="mt-0.5 text-[12px] text-foreground data-num">
                  {company.lanePricing ? `€${Math.round(company.lanePricing.lane_price_eur).toLocaleString()}` : "—"}
                </div>
              </div>
              <div>
                <span className="label-eyebrow">Facility</span>
                <div className="mt-0.5 text-[12px] text-foreground">
                  {company.facilityType || "—"} · {company.facilityAreaM2 > 0 ? company.facilityAreaM2.toLocaleString() + " m²" : "—"}
                </div>
              </div>
              <div>
                <span className="label-eyebrow">Freight</span>
                <div className="mt-0.5 text-[12px] text-foreground">{company.freightType || "—"}</div>
              </div>
              <div>
                <span className="label-eyebrow">SNI</span>
                <div className="mt-0.5 text-[12px] text-foreground data-num">{company.sniCode || "—"}</div>
              </div>
            </div>
          </div>

          {/* Key metrics */}
          <div className="mt-6 grid grid-cols-3 gap-6 border-b border-border pb-5">
            <div>
              <div className="label-eyebrow">Confidence</div>
              <div className="mt-2 flex items-center gap-1">
                {[1, 2, 3].map((i) => (
                  <span
                    key={i}
                    className={cn(
                      "h-1 w-6",
                      (company.confidence === "High" && i <= 3) ||
                        (company.confidence === "Medium" && i <= 2) ||
                        (company.confidence === "Low" && i <= 1)
                        ? "bg-[oklch(0.68_0.19_145)]"
                        : "bg-border",
                    )}
                  />
                ))}
              </div>
              <div className="mt-2 text-[13px] text-foreground">{company.confidence}</div>
            </div>
            <div>
              <div className="label-eyebrow">Eco-fit</div>
              <div className="mt-2 text-[13px] text-foreground">{company.sustainabilityRelevance}</div>
            </div>
            <div>
              <div className="label-eyebrow">Estimated potential</div>
              <div className="mt-2 text-[13px] text-foreground">{company.estimatedPotential}</div>
            </div>
          </div>

          {/* Overview */}
          <section className="mt-6">
            <div className="label-eyebrow mb-3">Overview</div>
            <p className="text-[14px] leading-relaxed text-foreground">{company.shortDescription}</p>
          </section>

          {/* Why this match */}
          <section className="mt-6 border-t border-border pt-6">
            <div className="label-eyebrow mb-3">Why this match</div>
            <p className="text-[14px] leading-relaxed text-foreground">{company.whyMatch}</p>
          </section>

          {/* Evidence */}
          <section className="mt-6 border-t border-border pt-6">
            <div className="label-eyebrow mb-3">Evidence</div>
            <ul className="divide-y divide-border">
              {company.evidence.map((e, i) => (
                <li key={i} className="py-3">
                  <div className="flex items-baseline justify-between gap-4">
                    <span className="label-eyebrow">{e.label}</span>
                    <span className="flex items-center gap-1 text-[11px] text-muted-foreground">
                      <ExternalLink className="h-3 w-3" strokeWidth={1.5} /> {e.source}
                    </span>
                  </div>
                  <p className="mt-1.5 text-[13px] leading-relaxed text-foreground">{e.detail}</p>
                </li>
              ))}
            </ul>
          </section>

          {/* Sales angle */}
          <section className="mt-6 border-t border-border pt-6">
            <div className="label-eyebrow mb-3">Suggested sales angle</div>
            <p className="border-l-2 border-primary pl-4 text-[14px] leading-relaxed text-foreground">
              {company.salesAngle}
            </p>
          </section>

          {/* Outreach trigger — opens focused overlay workspace */}
          <div className="mt-8">
            <Button size="lg" onClick={() => setShowOutreach(true)}>
              Generate outreach email
              <ArrowRight className="h-4 w-4" strokeWidth={1.5} />
            </Button>
          </div>
        </div>
      )}

      <OutreachDialog
        company={company}
        open={showOutreach}
        onOpenChange={setShowOutreach}
      />
    </div>
  );
}
