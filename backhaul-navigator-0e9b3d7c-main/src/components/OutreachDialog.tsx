import { useEffect, useState } from "react";
import { Dialog, DialogPortal, DialogOverlay } from "@/components/ui/dialog";
import * as DialogPrimitive from "@radix-ui/react-dialog";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Check, Copy, RotateCw, X, BookmarkCheck, Bookmark } from "lucide-react";
import { cn } from "@/lib/utils";
import type { Company } from "@/lib/types";
import { apiGenerateOutreach } from "@/lib/api";
import { isSaved, subscribe, toggleSaved } from "@/lib/store";

type Tone = "Professional" | "Concise" | "Sustainability-led";
type Lang = "EN" | "SV";

const selectClass =
  "h-9 rounded-full border border-border bg-secondary/60 px-4 text-[13px] focus:ring-2 focus:ring-primary/20 focus:border-primary/60";

export function OutreachDialog({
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

  const [tone, setTone] = useState<Tone>("Professional");
  const [lang, setLang] = useState<Lang>("EN");
  const [generating, setGenerating] = useState(false);
  const [copied, setCopied] = useState(false);
  const [savedDraft, setSavedDraft] = useState(false);
  const [editedSubject, setEditedSubject] = useState("");
  const [editedBody, setEditedBody] = useState("");

  // Fetch outreach from backend when company, tone, or lang changes
  useEffect(() => {
    if (!company || !open) return;
    let cancelled = false;
    setGenerating(true);

    apiGenerateOutreach({
      company_id: company.id,
      tone,
      lang,
    })
      .then((res) => {
        if (cancelled) return;
        setEditedSubject(res.subject);
        setEditedBody(res.body);
        setGenerating(false);
      })
      .catch(() => {
        if (cancelled) return;
        setEditedSubject(`Backhaul opportunity — ${company.name}`);
        setEditedBody(`Hi there,\n\nWe have backhaul capacity available near ${company.city}.\n\n{Sender}`);
        setGenerating(false);
      });

    return () => { cancelled = true; };
  }, [company?.id, tone, lang, open]);

  if (!company) return null;
  const saved = isSaved(company.id);

  const regenerate = () => {
    setGenerating(true);
    apiGenerateOutreach({
      company_id: company.id,
      tone,
      lang,
    })
      .then((res) => {
        setEditedSubject(res.subject);
        setEditedBody(res.body);
        setGenerating(false);
      })
      .catch(() => {
        setGenerating(false);
      });
  };

  const copy = async () => {
    await navigator.clipboard.writeText(`Subject: ${editedSubject}\n\n${editedBody}`);
    setCopied(true);
    setTimeout(() => setCopied(false), 1500);
  };

  const saveDraft = () => {
    if (!isSaved(company.id)) toggleSaved(company.id);
    setSavedDraft(true);
    setTimeout(() => setSavedDraft(false), 1500);
  };

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogPortal>
        <DialogOverlay className="z-[9998] bg-foreground/60 backdrop-blur-sm" />
        <DialogPrimitive.Content
          className={cn(
            "fixed left-[50%] top-[50%] z-[9999] grid w-[calc(100vw-2rem)] max-w-3xl translate-x-[-50%] translate-y-[-50%]",
            "max-h-[90vh] grid-rows-[auto_1fr_auto] border border-border bg-background shadow-[0_30px_80px_-20px_rgba(0,0,0,0.35)]",
            "duration-200 data-[state=open]:animate-in data-[state=closed]:animate-out data-[state=closed]:fade-out-0 data-[state=open]:fade-in-0 data-[state=closed]:zoom-out-95 data-[state=open]:zoom-in-95",
          )}
        >
          {/* Header */}
          <div className="flex items-start justify-between gap-6 border-b border-border px-8 py-6">
            <div className="min-w-0">
              <div className="label-eyebrow">Generated outreach email</div>
              <h2 className="mt-1 truncate text-[22px] font-normal leading-tight tracking-[-0.02em]">
                Email to {company.name}
              </h2>
              <p className="mt-1 text-[12px] text-muted-foreground">
                {company.city} · {company.industry}
              </p>
            </div>
            <DialogPrimitive.Close
              aria-label="Close"
              className="flex h-9 w-9 items-center justify-center rounded-full border border-border text-muted-foreground transition-colors hover:bg-muted hover:text-foreground"
            >
              <X className="h-4 w-4" strokeWidth={1.5} />
            </DialogPrimitive.Close>
          </div>

          {/* Body */}
          <div className="overflow-y-auto px-8 py-6">
            <div className="flex flex-wrap items-end justify-between gap-4 border-b border-border pb-5">
              <div className="text-[12px] text-muted-foreground">
                Customize tone and language, then save or copy the draft.
              </div>
              <div className="flex gap-4">
                <div>
                  <div className="label-eyebrow mb-1">Tone</div>
                  <Select value={tone} onValueChange={(v) => setTone(v as Tone)}>
                    <SelectTrigger className={`${selectClass} w-[160px]`}>
                      <SelectValue />
                    </SelectTrigger>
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
                    <SelectTrigger className={`${selectClass} w-[80px]`}>
                      <SelectValue />
                    </SelectTrigger>
                    <SelectContent>
                      <SelectItem value="EN">EN</SelectItem>
                      <SelectItem value="SV">SV</SelectItem>
                    </SelectContent>
                  </Select>
                </div>
              </div>
            </div>

            <div className="mt-6 space-y-6">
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
                  rows={16}
                  className="rounded-none border border-border bg-surface px-4 py-3 text-[14px] leading-relaxed text-foreground focus-visible:border-foreground focus-visible:ring-0"
                />
              </div>
            </div>
          </div>

          {/* Footer */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-t border-border bg-panel px-8 py-5">
            <Button variant="ghost" size="sm" onClick={regenerate} disabled={generating}>
              <RotateCw
                className={cn("h-3.5 w-3.5", generating && "animate-spin")}
                strokeWidth={1.5}
              />
              {generating ? "Regenerating" : "Regenerate"}
            </Button>
            <div className="flex flex-wrap items-center gap-2">
              <Button variant="outline" size="default" onClick={() => onOpenChange(false)}>
                Dismiss
              </Button>
              <Button variant="outline" size="default" onClick={saveDraft}>
                {saved || savedDraft ? (
                  <BookmarkCheck className="h-4 w-4" strokeWidth={1.5} />
                ) : (
                  <Bookmark className="h-4 w-4" strokeWidth={1.5} />
                )}
                {savedDraft ? "Saved" : "Save draft"}
              </Button>
              <Button size="default" onClick={copy}>
                {copied ? (
                  <Check className="h-4 w-4" strokeWidth={1.5} />
                ) : (
                  <Copy className="h-4 w-4" strokeWidth={1.5} />
                )}
                {copied ? "Copied" : "Copy email →"}
              </Button>
            </div>
          </div>
        </DialogPrimitive.Content>
      </DialogPortal>
    </Dialog>
  );
}
