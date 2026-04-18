import { createFileRoute, useNavigate } from "@tanstack/react-router";
import { useEffect, useState } from "react";
import { AppHeader } from "@/components/AppHeader";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { ArrowRight } from "lucide-react";
import { pushRecent, getRecent, subscribe } from "@/lib/store";

export const Route = createFileRoute("/")({
  head: () => ({
    meta: [
      { title: "Backhaul Copilot — Einride" },
      { name: "description", content: "Internal decision-support tool for finding backhaul opportunities on Einride return routes." },
    ],
  }),
  component: SearchPage,
});

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-1.5">
      <span className="label-eyebrow">{label}</span>
      {children}
    </div>
  );
}

function SearchPage() {
  const navigate = useNavigate();
  const [from, setFrom] = useState("Gothenburg");
  const [to, setTo] = useState("Stockholm");
  const [date, setDate] = useState(new Date(Date.now() + 86400000).toISOString().slice(0, 10));
  const [truckType, setTruckType] = useState("Electric — Class 8");
  const [capacity, setCapacity] = useState("33 pallets");
  const [, force] = useState(0);
  useEffect(() => subscribe(() => force((n) => n + 1)), []);

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    pushRecent({ from, to, date, truckType, capacity });
    navigate({
      to: "/results",
      search: { from, to, date, truckType, capacity },
    });
  };

  const recent = getRecent();

  const selectClass =
    "h-10 w-full rounded-full border border-border bg-secondary/60 px-4 text-[15px] focus:ring-2 focus:ring-primary/20 focus:border-primary/60 focus:outline-none";

  return (
    <div className="min-h-screen bg-background">
      <AppHeader />

      <main className="mx-auto max-w-3xl px-6 pb-24 pt-20">
        {/* Eyebrow */}
        <div className="mb-8 flex items-center gap-2 text-[11px] uppercase tracking-[0.12em] text-muted-foreground">
          <span className="h-1.5 w-1.5 rounded-full bg-primary" />
          AI-assisted prospecting · Internal use
        </div>

        {/* Headline */}
        <h1 className="text-[44px] font-normal leading-[1.05] tracking-[-0.02em] text-foreground md:text-[56px]">
          Turn empty miles
          <br />
          into new revenue.
        </h1>
        <p className="mt-6 max-w-xl text-[15px] leading-relaxed text-muted-foreground">
          Enter a planned return route. Backhaul Copilot ranks Swedish shippers most likely to need
          westbound capacity, explains why, and drafts the first outreach.
        </p>

        {/* Form — underline inputs, no card */}
        <form onSubmit={submit} className="mt-16 space-y-10">
          <div className="grid gap-x-12 gap-y-8 md:grid-cols-2">
            <Field label="From">
              <Input value={from} onChange={(e) => setFrom(e.target.value)} placeholder="Gothenburg" required />
            </Field>
            <Field label="To · Return destination">
              <Input value={to} onChange={(e) => setTo(e.target.value)} placeholder="Stockholm" required />
            </Field>
            <Field label="Date">
              <Input type="date" value={date} onChange={(e) => setDate(e.target.value)} required />
            </Field>
            <div className="grid grid-cols-2 gap-x-8">
              <Field label="Truck type">
                <Select value={truckType} onValueChange={setTruckType}>
                  <SelectTrigger className={selectClass}><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="Electric — Class 8">Electric — Class 8</SelectItem>
                    <SelectItem value="Electric — Class 6">Electric — Class 6</SelectItem>
                    <SelectItem value="Autonomous Pod">Autonomous Pod</SelectItem>
                    <SelectItem value="Diesel (transition)">Diesel (transition)</SelectItem>
                  </SelectContent>
                </Select>
              </Field>
              <Field label="Capacity">
                <Select value={capacity} onValueChange={setCapacity}>
                  <SelectTrigger className={selectClass}><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value="16 pallets">16 pallets</SelectItem>
                    <SelectItem value="24 pallets">24 pallets</SelectItem>
                    <SelectItem value="33 pallets">33 pallets</SelectItem>
                    <SelectItem value="40 pallets">40 pallets</SelectItem>
                  </SelectContent>
                </Select>
              </Field>
            </div>
          </div>

          <div className="pt-4">
            <Button type="submit" size="lg">
              Find backhaul opportunities
              <ArrowRight className="h-4 w-4" strokeWidth={1.5} />
            </Button>
          </div>
        </form>

        {/* Recent searches */}
        {recent.length > 0 && (
          <div className="mt-20 border-t border-border pt-8">
            <div className="label-eyebrow mb-4">Recent searches</div>
            <ul className="divide-y divide-border">
              {recent.map((r, i) => (
                <li key={i}>
                  <button
                    onClick={() => navigate({ to: "/results", search: r })}
                    className="group flex w-full items-center justify-between py-3 text-left text-[14px] hover:text-primary"
                  >
                    <span className="flex items-center gap-3">
                      <span className="text-foreground">{r.from}</span>
                      <ArrowRight className="h-3.5 w-3.5 text-muted-foreground" strokeWidth={1.5} />
                      <span className="text-foreground">{r.to}</span>
                      <span className="text-muted-foreground">· {r.date}</span>
                    </span>
                    <span className="text-[12px] uppercase tracking-[0.08em] text-muted-foreground group-hover:text-primary">
                      Open →
                    </span>
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
      </main>
    </div>
  );
}
