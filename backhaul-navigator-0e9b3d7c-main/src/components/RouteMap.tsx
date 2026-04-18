// Stylized SVG route — minimal industrial style, monochrome with single green accent.
type Stop = { name: string; x: number; y: number; highlight?: boolean };

export function RouteMap({
  from,
  to,
  stops = [],
}: {
  from: string;
  to: string;
  stops?: Stop[];
}) {
  return (
    <div className="relative h-full overflow-hidden border border-border bg-surface">
      <div className="absolute left-4 top-3 text-[10px] uppercase tracking-[0.12em] text-muted-foreground">
        Corridor
      </div>
      <svg viewBox="0 0 600 220" className="h-full w-full">
        <defs>
          <pattern id="dots" width="16" height="16" patternUnits="userSpaceOnUse">
            <circle cx="1" cy="1" r="0.6" fill="currentColor" className="text-border" />
          </pattern>
        </defs>
        <rect width="600" height="220" fill="url(#dots)" />

        {/* Route line — sharp, dashed */}
        <path
          d="M 80 150 L 220 130 L 360 100 L 470 95 L 540 90"
          stroke="currentColor"
          className="text-foreground"
          strokeWidth="1.25"
          fill="none"
          strokeDasharray="3 4"
        />

        {/* Origin */}
        <g transform="translate(80,150)">
          <rect x="-4" y="-4" width="8" height="8" className="fill-foreground" />
          <text x="0" y="-12" textAnchor="middle" className="fill-foreground text-[11px]" fontFamily="Helvetica Neue, sans-serif">
            {from}
          </text>
        </g>

        {/* Destination */}
        <g transform="translate(540,90)">
          <rect x="-4" y="-4" width="8" height="8" className="fill-primary" />
          <text x="0" y="-12" textAnchor="middle" className="fill-foreground text-[11px]" fontFamily="Helvetica Neue, sans-serif">
            {to}
          </text>
        </g>

        {stops.map((s, i) => (
          <g key={i} transform={`translate(${s.x},${s.y})`}>
            <circle r="3" className={s.highlight ? "fill-primary" : "fill-muted-foreground"} />
            <text x="0" y="-8" textAnchor="middle" className="fill-muted-foreground text-[10px]" fontFamily="Helvetica Neue, sans-serif">
              {s.name}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
}
