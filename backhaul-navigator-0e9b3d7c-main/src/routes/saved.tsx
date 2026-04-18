import { createFileRoute, Link } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { CompanyCard } from "@/components/CompanyCard";
import { CompanyDetail } from "@/components/CompanyDetail";
import { Button } from "@/components/ui/button";
import { apiGetSaved } from "@/lib/api";
import { candidateToCompany, type Company } from "@/lib/types";
import { setSavedIds, subscribe } from "@/lib/store";

export const Route = createFileRoute("/saved")({
  head: () => ({
    meta: [
      { title: "Saved prospects — Backhaul Copilot" },
      { name: "description", content: "Your shortlisted backhaul prospects." },
    ],
  }),
  component: SavedPage,
});

function SavedPage() {
  const [, force] = useState(0);
  useEffect(() => subscribe(() => force((n) => n + 1)), []);

  const [list, setList] = useState<Company[]>([]);
  const [loading, setLoading] = useState(true);
  const [selected, setSelected] = useState<Company | null>(null);
  const [open, setOpen] = useState(false);

  // Fetch saved companies from backend
  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    apiGetSaved()
      .then((res) => {
        if (cancelled) return;
        const companies = res.items.map((item) => candidateToCompany(item.company));
        setList(companies);
        // Sync local saved IDs
        setSavedIds(companies.map((c) => c.id));
        setLoading(false);
      })
      .catch(() => {
        if (cancelled) return;
        setLoading(false);
      });
    return () => { cancelled = true; };
  }, []);

  // Re-fetch when store changes (save/unsave triggers)
  useEffect(() => {
    const unsub = subscribe(() => {
      apiGetSaved()
        .then((res) => {
          const companies = res.items.map((item) => candidateToCompany(item.company));
          setList(companies);
        })
        .catch(() => {});
    });
    return unsub;
  }, []);

  return (
    <div className="min-h-screen bg-background">
      <AppHeader />
      <main className="mx-auto max-w-5xl px-6 py-12">
        <div className="label-eyebrow">Shortlist</div>
        <h1 className="mt-2 text-[34px] font-normal tracking-[-0.02em]">Saved prospects</h1>
        <p className="mt-3 text-[14px] text-muted-foreground">
          {loading ? "Loading…" : `${list.length} ${list.length === 1 ? "company" : "companies"} marked for follow-up.`}
        </p>

        {!loading && list.length === 0 ? (
          <div className="mt-12 border border-dashed border-border p-16 text-center">
            <h3 className="text-lg font-normal tracking-tight">No saved prospects yet</h3>
            <p className="mt-2 text-sm text-muted-foreground">
              Save companies from search results to build your shortlist.
            </p>
            <Button asChild className="mt-6">
              <Link to="/">Start a search →</Link>
            </Button>
          </div>
        ) : !loading ? (
          <div className="mt-10 border-t border-border">
            {list.map((c) => (
              <CompanyCard key={c.id} company={c} onClick={() => { setSelected(c); setOpen(true); }} />
            ))}
          </div>
        ) : null}
      </main>
      <CompanyDetail company={selected} open={open} onOpenChange={setOpen} />
    </div>
  );
}
