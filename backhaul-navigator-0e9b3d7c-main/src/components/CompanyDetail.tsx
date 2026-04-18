import { useMemo, useState, useEffect } from "react";
import { Sheet, SheetContent } from "@/components/ui/sheet";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Textarea } from "@/components/ui/textarea";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Bookmark, BookmarkCheck, Copy, Check, ArrowRight, ExternalLink, RotateCw } from "lucide-react";
import { FitScore } from "./FitScore";
import type { Company } from "@/data/mockCompanies";
import { isSaved, toggleSaved, subscribe } from "@/lib/store";

type Tone = "Professional" | "Concise" | "Sustainability-led";
type Lang = "EN" | "SV";

function adapt(body: string, tone: Tone, lang: Lang) {
  if (tone === "Concise") {
    return body.split("\n\n").slice(0, 2).join("\n\n") + (lang === "EN" ? "\n\nWorth a chat?\n\n{Sender}" : "\n\nVärt ett samtal?\n\n{Avsändare}");
  }
  if (tone === "Sustainability-led") {
    const intro = lang === "EN"
      ? "Reducing Scope 3 emissions on inland transport is one of the highest-leverage moves available right now — and Einride was built to make it operational, not aspirational.\n\n"
      : "Att minska Scope 3-utsläpp i inrikestransporter är en av de mest hävstångsdrivna åtgärder ni kan ta just nu — och Einride byggdes för att göra det operationellt, inte bara ambitiöst.\n\n";
    return intro + body;
  }
  return body;
}

function Section({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <section className="border-t border-border pt-8">
      <div className="label-eyebrow mb-4">{label}</div>
      {children}
    </section>
  );
}

const selectClass =
  "h-9 rounded-full border border-border bg-secondary/60 px-4 text-[13px] focus:ring-2 focus:ring-primary/20 focus:border-primary/60";

export function CompanyDetail({
  company,
  open,
  onOpenChange,
}: {
  company: Company | null;
  open: boolean;
  onOpenChange: (o: boolean) => void;
}) {
  const [, force] = useState(0);
  useEffect(() => subscribe(() => force((n) => n + 1)), []);
  const [showOutreach, setShowOutreach] = useState(false);
  const [tone, setTone] = useState<Tone>("Professional");
  const [lang, setLang] = useState<Lang>("EN");
  const [generating, setGenerating] = useState(false);
  const [copied, setCopied] = useState(false);
  const [editedSubject, setEditedSubject] = useState("");
  const [editedBody, setEditedBody] = useState("");

  const draft = useMemo(() => {
    if (!company) return { subject: "", body: "" };
    const base = lang === "EN" ? company.outreachDraftEN : company.outreachDraftSV;
    return { subject: base.subject, body: adapt(base.body, tone, lang) };
  }, [company, tone, lang]);

  useEffect(() => {
    setEditedSubject(draft.subject);
    setEditedBody(draft.body);
  }, [draft.subject, draft.body]);

  if (!company) return null;
  const saved = isSaved(company.id);

  const regenerate = () => {
    setGenerating(true);
    setTimeout(() => {
      setEditedSubject(draft.subject);
      setEditedBody(draft.body);
      setGenerating(false);
    }, 700);
  };

  const copy = async () => {
    await navigator.clipboard.writeText(`Subject: ${editedSubject}\n\n${editedBody}`);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  return (
    <Sheet open={open} onOpenChange={onOpenChange}>
      <SheetContent
        side="right"
        className="w-full overflow-y-auto border-l border-border bg-surface px-8 py-10 sm:max-w-2xl"
      >
        {/* Header */}
        <div className="flex items-start justify-between gap-6">
          <div className="flex items-start gap-5">
            <FitScore score={company.fitScore} size="lg" />
            <div>
              <div className="label-eyebrow">{company.industry}</div>
              <h2 className="mt-1 text-[26px] font-normal leading-tight tracking-[-0.02em]">
                {company.name}
              </h2>
              <p className="mt-1 text-[13px] text-muted-foreground">
                {company.city} · {company.locationAlongRoute === "Origin"
                  ? "Near origin"
                  : company.locationAlongRoute === "Destination"
                    ? "Near destination"
                    : "Mid-corridor"}
              </p>
            </div>
          </div>
          <Button
            variant="outline"
            size="sm"
            onClick={() => toggleSaved(company.id)}
          >
            {saved ? <BookmarkCheck className="h-4 w-4" strokeWidth={1.5} /> : <Bookmark className="h-4 w-4" strokeWidth={1.5} />}
            {saved ? "Saved" : "Save"}
          </Button>
        </div>

        {/* Tags */}
        <div className="mt-6 flex flex-wrap gap-1.5">
          {company.tags.map((t) => (
            <Badge key={t} variant="secondary">{t}</Badge>
          ))}
        </div>

        {/* Key metrics */}
        <div className="mt-8 grid grid-cols-3 gap-6 border-y border-border py-6">
          <div>
            <div className="label-eyebrow">Confidence</div>
            <div className="mt-2 flex items-center gap-1">
              {[1, 2, 3].map((i) => (
                <span
                  key={i}
                  className={`h-1 w-8 ${
                    (company.confidence === "High" && i <= 3) ||
                    (company.confidence === "Medium" && i <= 2) ||
                    (company.confidence === "Low" && i <= 1)
                      ? "bg-primary"
                      : "bg-border"
                  }`}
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
        <Section label="Overview">
          <p className="text-[15px] leading-relaxed text-foreground">{company.shortDescription}</p>
        </Section>

        {/* Why this match */}
        <Section label="Why this match">
          <p className="text-[15px] leading-relaxed text-foreground">{company.whyMatch}</p>
        </Section>

        {/* Evidence */}
        <Section label="Evidence">
          <ul className="divide-y divide-border">
            {company.evidence.map((e, i) => (
              <li key={i} className="py-4">
                <div className="flex items-baseline justify-between gap-4">
                  <span className="label-eyebrow">{e.label}</span>
                  <span className="flex items-center gap-1 text-[11px] text-muted-foreground">
                    <ExternalLink className="h-3 w-3" strokeWidth={1.5} /> {e.source}
                  </span>
                </div>
                <p className="mt-2 text-[14px] leading-relaxed text-foreground">{e.detail}</p>
              </li>
            ))}
          </ul>
        </Section>

        {/* Sales angle */}
        <Section label="Suggested sales angle">
          <p className="border-l-2 border-primary pl-4 text-[15px] leading-relaxed text-foreground">
            {company.salesAngle}
          </p>
        </Section>

        {/* Outreach */}
        <div className="mt-10">
          {!showOutreach ? (
            <Button className="w-full" size="lg" onClick={() => setShowOutreach(true)}>
              Generate outreach email
              <ArrowRight className="h-4 w-4" strokeWidth={1.5} />
            </Button>
          ) : (
            <div className="border-t border-border pt-8">
              <div className="flex items-end justify-between gap-4">
                <div>
                  <div className="label-eyebrow">Outreach draft</div>
                  <h3 className="mt-1 text-[20px] font-normal tracking-tight">Email to {company.name}</h3>
                </div>
                <div className="flex gap-3">
                  <div>
                    <div className="label-eyebrow mb-1">Tone</div>
                    <Select value={tone} onValueChange={(v) => setTone(v as Tone)}>
                      <SelectTrigger className={`${selectClass} w-[150px]`}><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="Professional">Professional</SelectItem>
                        <SelectItem value="Concise">Concise</SelectItem>
                        <SelectItem value="Sustainability-led">Sustainability-led</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                  <div>
                    <div className="label-eyebrow mb-1">Lang</div>
                    <Select value={lang} onValueChange={(v) => setLang(v as Lang)}>
                      <SelectTrigger className={`${selectClass} w-[80px]`}><SelectValue /></SelectTrigger>
                      <SelectContent>
                        <SelectItem value="EN">EN</SelectItem>
                        <SelectItem value="SV">SV</SelectItem>
                      </SelectContent>
                    </Select>
                  </div>
                </div>
              </div>

              <div className="mt-8 space-y-8">
                <div>
                  <div className="label-eyebrow mb-2">Subject</div>
                  <Input
                    value={editedSubject}
                    onChange={(e) => setEditedSubject(e.target.value)}
                    disabled={generating}
                  />
                </div>
                <div>
                  <div className="label-eyebrow mb-2">Body</div>
                  <Textarea
                    value={editedBody}
                    onChange={(e) => setEditedBody(e.target.value)}
                    disabled={generating}
                    rows={14}
                    className="rounded-none border-0 border-b border-border bg-transparent px-0 text-[15px] leading-relaxed text-foreground focus-visible:ring-0 focus-visible:border-foreground"
                  />
                </div>
              </div>

              <div className="mt-6 flex items-center justify-between border-t border-border pt-6">
                <Button variant="ghost" size="sm" onClick={regenerate} disabled={generating}>
                  <RotateCw className={`h-3.5 w-3.5 ${generating ? "animate-spin" : ""}`} strokeWidth={1.5} />
                  {generating ? "Regenerating" : "Regenerate"}
                </Button>
                <Button size="default" onClick={copy}>
                  {copied ? <Check className="h-4 w-4" strokeWidth={1.5} /> : <Copy className="h-4 w-4" strokeWidth={1.5} />}
                  {copied ? "Copied" : "Copy draft →"}
                </Button>
              </div>
            </div>
          )}
        </div>
      </SheetContent>
    </Sheet>
  );
}
