"use client";

import { ArrowRightIcon, CheckCircle2Icon, ExternalLinkIcon, MoonIcon, ShieldCheckIcon, ShoppingBagIcon, SparklesIcon, SunIcon, XCircleIcon } from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { formatVnd } from "@/lib/api";
import { useI18n } from "@/lib/i18n";
import type { AiFrameLink, AiProductCardData, AiRoutineCardData } from "@/lib/types";
import { cn } from "@/lib/utils";

interface Props {
  card: AiRoutineCardData;
  frame: AiFrameLink | null;
}

const PM_NIGHTS = ["PM1", "PM2", "PM3", "PM4"] as const;

export function AiRoutineCard({ card, frame }: Props) {
  const { t } = useI18n();
  const [night, setNight] = useState<(typeof PM_NIGHTS)[number]>("PM1");
  const amSteps = card.sessions["AM"] ?? [];
  const pmSteps = card.sessions[night] ?? [];
  const isRecNight = card.rec_nights.includes(night);

  return (
    <Card className="mt-2 gap-3 border-primary/25 bg-card/95 py-4 shadow-xs">
      <CardHeader className="gap-2 px-4 py-0">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-1.5 text-sm">
            <ShieldCheckIcon className="size-4 text-primary" />
            <span>{card.eff_goal_name}</span>
          </CardTitle>
          <div className="flex flex-wrap gap-1">
            <Badge variant="secondary" className="text-xs">
              {t(`Vòng ${card.max_ring}`, `Ring ${card.max_ring}`)}
            </Badge>
            {card.sandwich_mode && (
              <Badge variant="outline" className="text-xs">
                Sandwich
              </Badge>
            )}
            {card.fa_lock && (
              <Badge variant="outline" className="border-amber-500/40 text-xs text-amber-700 dark:text-amber-300">
                FA-Safe
              </Badge>
            )}
            <Badge variant="outline" className="text-xs text-muted-foreground">
              22/22 ✓ • {Math.round(card.solve_ms)}ms
            </Badge>
            {card.estimated_total_vnd ? (
              <Badge variant="secondary" className="num text-xs">
                ~{formatVnd(card.estimated_total_vnd)}
              </Badge>
            ) : null}
          </div>
        </div>
      </CardHeader>

      <CardContent className="grid gap-4 px-4 py-0 sm:grid-cols-2">
        {/* Morning */}
        <div className="rounded-xl border bg-muted/30 p-3">
          <div className="mb-2 flex items-center gap-1.5 text-xs font-semibold">
            <SunIcon className="size-3.5 text-amber-500" />
            <span>{t("Buổi Sáng (Hằng ngày)", "Morning (Daily)")}</span>
          </div>
          <ol className="grid gap-1.5 text-xs">
            {amSteps.map((s, idx) => (
              <li key={`am-${idx}-${s.lt}`} className="flex items-start gap-1.5 leading-snug">
                <span className="mt-0.5 shrink-0 font-mono text-xs text-muted-foreground">{idx + 1}.</span>
                <div className="min-w-0">
                  <span className="mr-1 rounded bg-background px-1 py-0.5 font-mono text-xs text-primary">{s.lt}</span>
                  <span className="font-medium">{s.label}</span>
                  {s.notes.length > 0 && (
                    <p className="mt-0.5 text-xs text-muted-foreground">{s.notes.join(" • ")}</p>
                  )}
                  <StepProductPicks items={s.suggested_products} />
                </div>
              </li>
            ))}
          </ol>
        </div>

        {/* Evening 4-night Skin Cycling */}
        <div className="rounded-xl border bg-muted/30 p-3">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-1.5">
            <div className="flex items-center gap-1.5 text-xs font-semibold">
              <MoonIcon className="size-3.5 text-indigo-500" />
              <span>{t("Buổi Tối (Skin Cycling 4 đêm)", "Evening (4-Night Cycling)")}</span>
            </div>
            <span className="text-xs text-muted-foreground">
              {isRecNight ? t("Phục hồi thuần", "Recovery night") : t("Đặc trị", "Active night")}
            </span>
          </div>

          <div className="mb-2.5 grid grid-cols-4 gap-1">
            {PM_NIGHTS.map((n, i) => {
              const rec = card.rec_nights.includes(n);
              const active = night === n;
              return (
                <button
                  key={n}
                  type="button"
                  onClick={() => setNight(n)}
                  className={cn(
                    "rounded-md border px-1.5 py-1 text-xs font-medium transition-colors",
                    active
                      ? "border-primary bg-primary text-primary-foreground"
                      : "bg-background text-muted-foreground hover:border-primary/40 hover:text-foreground",
                  )}
                >
                  {t(`Tối ${i + 1}`, `N${i + 1}`)} {rec ? "•" : ""}
                </button>
              );
            })}
          </div>

          <ol className="grid gap-1.5 text-xs">
            {pmSteps.map((s, idx) => (
              <li key={`${night}-${idx}-${s.lt}`} className="flex items-start gap-1.5 leading-snug">
                <span className="mt-0.5 shrink-0 font-mono text-xs text-muted-foreground">{idx + 1}.</span>
                <div className="min-w-0">
                  <span className="mr-1 rounded bg-background px-1 py-0.5 font-mono text-xs text-primary">{s.lt}</span>
                  <span className="font-medium">{s.label}</span>
                  {s.notes.length > 0 && (
                    <p className="mt-0.5 text-xs text-muted-foreground">{s.notes.join(" • ")}</p>
                  )}
                  <StepProductPicks items={s.suggested_products} />
                </div>
              </li>
            ))}
          </ol>
        </div>
      </CardContent>

      {/* Synergies & Existing items */}
      {(card.synergies.length > 0 || card.kept_existing.length > 0 || card.dropped_existing.length > 0) && (
        <div className="grid gap-2 border-t px-4 pt-3 text-xs">
          {card.synergies.length > 0 && (
            <div>
              <p className="mb-1 flex items-center gap-1 font-semibold text-primary">
                <SparklesIcon className="size-3.5" />
                {t("Cặp hoạt chất ++ SIÊU HỢP:", "Synergistic active pairs:")}
              </p>
              <ul className="grid gap-1 text-muted-foreground">
                {card.synergies.slice(0, 3).map((syn, i) => (
                  <li key={i}>
                    <span className="font-medium text-foreground">{syn.pair.join(" + ")}</span>: {syn.mechanism}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {card.kept_existing.length > 0 && (
            <p className="flex items-start gap-1.5 text-muted-foreground">
              <CheckCircle2Icon className="mt-0.5 size-3.5 shrink-0 text-emerald-600" />
              <span>
                <strong className="text-foreground">{t("Giữ lại đồ sẵn có:", "Kept existing actives:")}</strong>{" "}
                {card.kept_existing.join(", ")}
              </span>
            </p>
          )}

          {card.dropped_existing.map((d, i) => (
            <p key={i} className="flex items-start gap-1.5 text-muted-foreground">
              <XCircleIcon className="mt-0.5 size-3.5 shrink-0 text-destructive" />
              <span>
                <strong className="text-foreground">{t("Đã tách/loại", "Excluded")} {d.active}:</strong> {d.reason}
              </span>
            </p>
          ))}
        </div>
      )}

      {frame && (
        <CardFooter className="border-t px-4 pt-3 pb-0">
          <Button asChild size="sm" className="w-full sm:w-auto">
            <Link href={frame.builder_path}>
              {t("Mở khung này trong Routine builder", "Open frame in Routine builder")}
              <ArrowRightIcon className="size-4" />
            </Link>
          </Button>
        </CardFooter>
      )}
    </Card>
  );
}

function StepProductPicks({ items }: { items?: AiProductCardData[] }) {
  if (!items || items.length === 0) return null;
  return (
    <div className="mt-1.5 grid gap-1">
      {items.slice(0, 2).map((p) => (
        <div
          key={p.id}
          className="flex items-center gap-1.5 rounded-lg border bg-background/85 px-2 py-1 text-[11px]"
        >
          {p.image_url ? (
            <img src={p.image_url} alt={p.name} loading="lazy" className="size-6 shrink-0 rounded object-contain bg-white" />
          ) : (
            <ShoppingBagIcon className="size-3.5 shrink-0 text-muted-foreground" />
          )}
          <div className="min-w-0 flex-1">
            <Link
              href={`/products?q=${encodeURIComponent(`${p.brand} ${p.name}`.slice(0, 50))}`}
              className="block truncate font-medium text-foreground hover:text-primary hover:underline"
            >
              {p.brand} — {p.name}
            </Link>
            <span className="num text-[10px] text-muted-foreground">
              {p.price_vnd ? formatVnd(p.price_vnd) : "—"} • {p.fit_score}/100
            </span>
          </div>
          {p.shopee_url && (
            <a
              href={p.shopee_url}
              target="_blank"
              rel="noopener noreferrer"
              className="shrink-0 rounded px-1 py-0.5 text-[10px] font-medium text-primary hover:bg-primary/10"
              aria-label={`Shopee ${p.name}`}
            >
              <ExternalLinkIcon className="size-3" />
            </a>
          )}
        </div>
      ))}
    </div>
  );
}
