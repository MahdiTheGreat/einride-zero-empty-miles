import { Badge } from "@/components/ui/badge";
import { FitScore } from "./FitScore";
import { ArrowRight } from "lucide-react";
import type { Company } from "@/lib/types";
import { cn } from "@/lib/utils";

export function CompanyCard({
  company,
  onClick,
  active,
}: {
  company: Company;
  onClick?: () => void;
  active?: boolean;
}) {
  return (
    <button
      onClick={onClick}
      className={cn(
        "group block w-full border-b border-border bg-surface px-6 py-6 text-left transition-colors hover:bg-muted/60",
        active && "bg-muted",
      )}
    >
      <div className="flex items-start gap-6">
        <FitScore score={company.fitScore} />

        <div className="min-w-0 flex-1">
          <div className="flex items-baseline justify-between gap-4">
            <div className="min-w-0">
              <h3 className="truncate text-[19px] font-normal leading-tight tracking-tight text-foreground">
                {company.name}
              </h3>
              <div className="mt-1 flex flex-wrap items-center gap-x-4 gap-y-1 text-[12px] text-muted-foreground">
                <span>{company.city}</span>
                <span className="text-border">·</span>
                <span>{company.industry}</span>
                <span className="text-border">·</span>
                <span className="uppercase tracking-[0.08em]">
                  {company.locationAlongRoute === "Origin"
                    ? "Near origin"
                    : company.locationAlongRoute === "Destination"
                      ? "Near destination"
                      : "Mid-corridor"}
                </span>
                {company.sustainabilityRelevance === "High" && (
                  <>
                    <span className="text-border">·</span>
                    <span className="uppercase tracking-[0.08em] text-primary">High eco-fit</span>
                  </>
                )}
              </div>
            </div>
            <ArrowRight className="mt-1 h-4 w-4 shrink-0 text-muted-foreground transition-transform group-hover:translate-x-1 group-hover:text-foreground" strokeWidth={1.5} />
          </div>

          <p className="mt-3 line-clamp-2 max-w-3xl text-[14px] leading-relaxed text-muted-foreground">
            {company.shortDescription}
          </p>

          <div className="mt-4 flex flex-wrap gap-1.5">
            {company.tags.map((t) => (
              <Badge key={t} variant="secondary">
                {t}
              </Badge>
            ))}
          </div>
        </div>
      </div>
    </button>
  );
}
