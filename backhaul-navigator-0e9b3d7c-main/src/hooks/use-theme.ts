import { useEffect, useState } from "react";

const STORAGE_KEY = "einride-theme";
type Theme = "light" | "dark";

function getStored(): Theme | null {
  if (typeof window === "undefined") return null;
  const stored = window.localStorage.getItem(STORAGE_KEY) as Theme | null;
  return stored === "light" || stored === "dark" ? stored : null;
}

function apply(theme: Theme) {
  if (typeof document === "undefined") return;
  document.documentElement.classList.toggle("dark", theme === "dark");
}

export function useTheme() {
  // Always start as "light" on both server and first client render to avoid hydration mismatch.
  const [theme, setThemeState] = useState<Theme>("light");
  const [mounted, setMounted] = useState(false);

  // After mount, sync to stored preference.
  useEffect(() => {
    const stored = getStored();
    if (stored && stored !== theme) setThemeState(stored);
    setMounted(true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!mounted) return;
    apply(theme);
    try { window.localStorage.setItem(STORAGE_KEY, theme); } catch {}
  }, [theme, mounted]);

  // Sync across tabs/components
  useEffect(() => {
    const onStorage = (e: StorageEvent) => {
      if (e.key === STORAGE_KEY && (e.newValue === "light" || e.newValue === "dark")) {
        setThemeState(e.newValue);
      }
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  return {
    theme,
    isDark: theme === "dark",
    mounted,
    setTheme: setThemeState,
    toggle: () => setThemeState((t) => (t === "dark" ? "light" : "dark")),
  };
}
