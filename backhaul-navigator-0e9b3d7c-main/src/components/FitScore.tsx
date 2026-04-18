import { cn } from "@/lib/utils";

export function FitScore({ score, size = "md" }: { score: number; size?: "sm" | "md" | "lg" }) {
  const dim =
    size === "lg"
      ? "h-16 w-16 text-2xl"
      : size === "sm"
        ? "h-10 w-10 text-xs"
        : "h-14 w-14 text-lg";

  // Single visual treatment — flat, monospaced numeral, accent for top tier
  const tone =
    score >= 85
      ? "bg-primary text-primary-foreground"
      : score >= 70
        ? "bg-foreground text-background"
        : "bg-muted text-foreground border border-border";

  return (
    <div
      className={cn(
        "flex flex-col items-center justify-center font-normal tabular-nums",
        tone,
        dim,
      )}
    >
      <span className="leading-none tracking-tight">{score}</span>
      <span className="mt-0.5 text-[8px] uppercase tracking-[0.12em] opacity-70">Fit</span>
    </div>
  );
}
