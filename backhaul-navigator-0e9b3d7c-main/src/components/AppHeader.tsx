import { Link } from "@tanstack/react-router";
import { Moon, Sun } from "lucide-react";
import { cn } from "@/lib/utils";
import { useTheme } from "@/hooks/use-theme";
import einrideLogo from "@/assets/einride-logo.png";

const navItems = [
  { label: "Platform", href: "#", disabled: true },
  { label: "Live", href: "#", disabled: true, live: true },
  { label: "Backhaul Copilot", href: "/" as const, active: true },
  { label: "More", href: "#", disabled: true },
];

export function AppHeader() {
  const { isDark, toggle, mounted } = useTheme();
  return (
    <header className="sticky top-0 z-40 border-b border-border bg-background/95 backdrop-blur">
      <div className="flex h-12 items-center justify-between px-5">
        {/* Left — module nav */}
        <div className="flex items-center gap-7">
          <Link to="/" className="flex items-center gap-2.5" aria-label="Einride">
            <img
              src={einrideLogo}
              alt="Einride"
              className={cn(
                "h-7 w-auto select-none",
                isDark && "invert",
              )}
              draggable={false}
            />
          </Link>

          <nav className="flex items-center gap-5 text-[12px]">
            {navItems.map((it) => (
              <span
                key={it.label}
                className={cn(
                  "flex items-center gap-1.5",
                  it.active ? "text-foreground" : "text-muted-foreground",
                  it.disabled && "cursor-default",
                )}
              >
                {it.live && <span className="live-dot" />}
                {it.label}
              </span>
            ))}
          </nav>
        </div>

        {/* Right — system status */}
        <div className="flex items-center gap-5 text-[11px] uppercase tracking-[0.1em] text-muted-foreground">
          <Link
            to="/saved"
            className="text-muted-foreground hover:text-foreground"
            activeProps={{ className: "text-foreground" }}
          >
            Saved
          </Link>
          <span className="hidden items-center gap-1.5 border-l border-border pl-5 sm:flex">
            <span className="live-dot" />
            <span className="data-num text-foreground">SYS · OK</span>
          </span>
          <span className="hidden items-center gap-1.5 md:flex data-num">
            v0.4.2
          </span>
          <button
            onClick={toggle}
            aria-label={isDark ? "Switch to light mode" : "Switch to dark mode"}
            title={isDark ? "Light mode" : "Dark mode"}
            suppressHydrationWarning
            className="flex h-7 w-7 items-center justify-center border border-border text-muted-foreground hover:border-foreground hover:text-foreground"
          >
            {mounted ? (
              isDark ? (
                <Sun className="h-3.5 w-3.5" strokeWidth={1.5} />
              ) : (
                <Moon className="h-3.5 w-3.5" strokeWidth={1.5} />
              )
            ) : (
              <Moon className="h-3.5 w-3.5 opacity-0" strokeWidth={1.5} />
            )}
          </button>
        </div>
      </div>
    </header>
  );
}
