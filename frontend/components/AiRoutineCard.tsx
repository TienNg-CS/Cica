"use client";

import {
  ArrowRightIcon,
  CheckCircle2Icon,
  ExternalLinkIcon,
  MoonIcon,
  PlusIcon,
  ShieldCheckIcon,
  ShoppingBagIcon,
  SparklesIcon,
  SunIcon,
  XCircleIcon,
} from "lucide-react";
import Link from "next/link";
import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardFooter, CardHeader, CardTitle } from "@/components/ui/card";
import { formatVnd } from "@/lib/api";
import { builderAddUrl, builderFrameUrl, collectFrameProductIds } from "@/lib/builderSync";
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
  const { am: pickedAm, pm: pickedPm } = collectFrameProductIds(card);
  const hasSuggestedPicks = pickedAm.length > 0 || pickedPm.length > 0;

  return (
    <Card className="mt-2 gap-0 overflow-hidden border-primary/25 bg-card py-0 shadow-sm">
      <CardHeader className="gap-2 border-b bg-accent/25 px-4 py-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2 text-sm font-semibold">
            <span className="grid size-6 place-items-center rounded-md bg-primary/15 text-primary">
              <ShieldCheckIcon className="size-3.5" />
            </span>
            <span>{card.eff_goal_name}</span>
          </CardTitle>
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge variant="secondary" className="bg-background/80 text-xs">
              {t(`Vòng ${card.max_ring}`, `Ring ${card.max_ring}`)}
            </Badge>
            {card.sandwich_mode && (
              <Badge variant="outline" className="bg-background/70 text-xs">
                Sandwich
              </Badge>
            )}
            {card.fa_lock && (
              <Badge variant="outline" className="border-warning/40 bg-warning-soft/60 text-xs text-warning">
                FA-Safe
              </Badge>
            )}
            <Badge variant="outline" className="num bg-background/70 font-mono text-xs text-good">
              22/22 ✓ · {Math.round(card.solve_ms)}ms
            </Badge>
            {card.estimated_total_vnd ? (
              <Badge variant="secondary" className="num bg-background/80 text-xs font-semibold">
                ~{formatVnd(card.estimated_total_vnd)}
              </Badge>
            ) : null}
          </div>
        </div>
      </CardHeader>

      <CardContent className="grid gap-3.5 p-4 sm:grid-cols-2">
        {/* Morning */}
        <div className="flex flex-col overflow-hidden rounded-xl border bg-card">
          <div className="flex items-center justify-between gap-2 border-b bg-warning-soft/45 px-3 py-2">
            <div className="flex items-center gap-1.5 text-xs font-semibold">
              <SunIcon className="size-3.5 text-warning" />
              <span>{t("Buổi Sáng", "Morning")}</span>
            </div>
            <span className="text-xs text-muted-foreground">{t("Hằng ngày", "Daily")}</span>
          </div>
          <ol className="grid gap-2.5 p-3 text-xs">
            {amSteps.map((s, idx) => (
              <li key={`am-${idx}-${s.lt}`} className="flex items-start gap-2 leading-snug">
                <span className="num mt-0.5 grid size-5 shrink-0 place-items-center rounded-md bg-muted font-mono text-[11px] font-semibold text-muted-foreground">
                  {String(idx + 1).padStart(2, "0")}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="rounded bg-accent px-1.5 py-0.5 font-mono text-[11px] font-semibold text-accent-foreground">
                      {s.lt}
                    </span>
                    <span className="font-medium text-foreground">{s.label}</span>
                  </div>
                  {s.notes.length > 0 && (
                    <p className="mt-0.5 text-xs text-muted-foreground">{s.notes.join(" • ")}</p>
                  )}
                  <StepProductPicks items={s.suggested_products} session="am" />
                </div>
              </li>
            ))}
          </ol>
        </div>

        {/* Evening 4-night Skin Cycling */}
        <div className="flex flex-col overflow-hidden rounded-xl border bg-card">
          <div className="flex flex-wrap items-center justify-between gap-1.5 border-b bg-info-soft/45 px-3 py-2">
            <div className="flex items-center gap-1.5 text-xs font-semibold">
              <MoonIcon className="size-3.5 text-info" />
              <span>{t("Buổi Tối · 4 đêm", "Evening · 4 Nights")}</span>
            </div>
            <span
              className={cn(
                "rounded-full px-2 py-0.5 text-[11px] font-medium",
                isRecNight ? "bg-good-soft text-good" : "bg-primary/12 text-primary",
              )}
            >
              {isRecNight ? t("Phục hồi", "Recovery") : t("Đặc trị", "Active")}
            </span>
          </div>

          <div className="p-3">
            <div className="mb-3 grid grid-cols-4 gap-1 rounded-lg bg-muted/70 p-1">
              {PM_NIGHTS.map((n, i) => {
                const rec = card.rec_nights.includes(n);
                const active = night === n;
                return (
                  <button
                    key={n}
                    type="button"
                    onClick={() => setNight(n)}
                    className={cn(
                      "rounded-md px-1.5 py-1 text-xs font-medium transition-all",
                      active
                        ? "bg-card text-foreground shadow-xs ring-1 ring-border"
                        : "text-muted-foreground hover:text-foreground",
                    )}
                  >
                    {t(`Tối ${i + 1}`, `N${i + 1}`)}
                    {rec && <span className="ml-0.5 text-good" aria-hidden="true">•</span>}
                  </button>
                );
              })}
            </div>

            <ol className="grid gap-2.5 text-xs">
              {pmSteps.map((s, idx) => (
                <li key={`${night}-${idx}-${s.lt}`} className="flex items-start gap-2 leading-snug">
                  <span className="num mt-0.5 grid size-5 shrink-0 place-items-center rounded-md bg-muted font-mono text-[11px] font-semibold text-muted-foreground">
                    {String(idx + 1).padStart(2, "0")}
                  </span>
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="rounded bg-accent px-1.5 py-0.5 font-mono text-[11px] font-semibold text-accent-foreground">
                        {s.lt}
                      </span>
                      <span className="font-medium text-foreground">{s.label}</span>
                    </div>
                    {s.notes.length > 0 && (
                      <p className="mt-0.5 text-xs text-muted-foreground">{s.notes.join(" • ")}</p>
                    )}
                    <StepProductPicks items={s.suggested_products} session="pm" />
                  </div>
                </li>
              ))}
            </ol>
          </div>
        </div>
      </CardContent>

      {/* Synergies & Existing items */}
      {(card.synergies.length > 0 || card.kept_existing.length > 0 || card.dropped_existing.length > 0) && (
        <div className="grid gap-2.5 border-t bg-muted/25 px-4 py-3 text-xs">
          {card.synergies.length > 0 && (
            <div>
              <p className="mb-1.5 flex items-center gap-1.5 font-semibold text-primary">
                <SparklesIcon className="size-3.5" />
                {t("Cặp hoạt chất ++ kết hợp tối ưu", "Synergistic active pairs")}
              </p>
              <ul className="grid gap-1 text-muted-foreground">
                {card.synergies.slice(0, 3).map((syn, i) => (
                  <li key={i} className="rounded-lg bg-card/80 px-2.5 py-1.5 ring-1 ring-border/60">
                    <span className="font-medium text-foreground">{syn.pair.join(" + ")}</span>
                    <span className="mx-1 text-muted-foreground">·</span>
                    {syn.mechanism}
                  </li>
                ))}
              </ul>
            </div>
          )}

          {card.kept_existing.length > 0 && (
            <p className="flex items-start gap-1.5 text-muted-foreground">
              <CheckCircle2Icon className="mt-0.5 size-3.5 shrink-0 text-good" />
              <span>
                <strong className="text-foreground">{t("Giữ lại đồ sẵn có:", "Kept existing actives:")}</strong>{" "}
                {card.kept_existing.join(", ")}
              </span>
            </p>
          )}

          {card.dropped_existing.map((d, i) => (
            <p key={i} className="flex items-start gap-1.5 text-muted-foreground">
              <XCircleIcon className="mt-0.5 size-3.5 shrink-0 text-danger" />
              <span>
                <strong className="text-foreground">{t("Đã tách/loại", "Excluded")} {d.active}:</strong> {d.reason}
              </span>
            </p>
          ))}
        </div>
      )}

      {frame && (
        <CardFooter className="flex flex-wrap gap-2 border-t bg-card px-4 py-3">
          <Button asChild size="sm" className="group w-full sm:w-auto">
            <Link href={builderFrameUrl(frame.builder_path, card)}>
              {hasSuggestedPicks
                ? t("Mở khung & sản phẩm trong Routine builder", "Open frame & picks in Routine builder")
                : t("Mở khung này trong Routine builder", "Open frame in Routine builder")}
              <ArrowRightIcon className="size-4 transition-transform group-hover:translate-x-0.5" />
            </Link>
          </Button>
          {hasSuggestedPicks && (
            <Button asChild size="sm" variant="outline" className="w-full sm:w-auto">
              <Link href={frame.builder_path}>
                {t("Chỉ mở khung trống", "Open empty frame only")}
              </Link>
            </Button>
          )}
        </CardFooter>
      )}
    </Card>
  );
}

function StepProductPicks({ items, session }: { items?: AiProductCardData[]; session: "am" | "pm" }) {
  const { t } = useI18n();
  if (!items || items.length === 0) return null;
  return (
    <div className="mt-2 grid gap-1.5">
      {items.slice(0, 2).map((p) => (
        <div
          key={p.id}
          className="flex items-center gap-2 rounded-lg border bg-background/85 px-2 py-1.5 text-[11px] transition-colors hover:border-primary/40"
        >
          {p.image_url ? (
            <img src={p.image_url} alt={p.name} loading="lazy" className="size-7 shrink-0 rounded-md bg-white object-contain p-0.5 ring-1 ring-border/50" />
          ) : (
            <span className="grid size-7 shrink-0 place-items-center rounded-md bg-muted text-muted-foreground">
              <ShoppingBagIcon className="size-3.5" />
            </span>
          )}
          <div className="min-w-0 flex-1">
            <Link
              href={`/products?q=${encodeURIComponent(`${p.brand} ${p.name}`.slice(0, 50))}`}
              className="block truncate font-medium text-foreground hover:text-primary hover:underline"
            >
              {p.brand} — {p.name}
            </Link>
            <span className="num text-[11px] text-muted-foreground">
              {p.price_vnd ? formatVnd(p.price_vnd) : "—"} · {p.fit_score}/100
            </span>
          </div>
          <Link
            href={builderAddUrl(p.id, session)}
            className="inline-flex h-6 shrink-0 items-center gap-0.5 rounded-md border bg-card px-1.5 text-[11px] font-medium text-foreground transition-colors hover:border-primary/50 hover:text-primary"
            title={session === "am" ? t("Thêm vào buổi Sáng trong Routine builder", "Add to Morning in Routine builder") : t("Thêm vào buổi Tối trong Routine builder", "Add to Evening in Routine builder")}
          >
            <PlusIcon className="size-3" />
            {session === "am" ? t("Sáng", "AM") : t("Tối", "PM")}
          </Link>
          {p.shopee_url && (
            <a
              href={p.shopee_url}
              target="_blank"
              rel="noopener noreferrer"
              className="grid size-6 shrink-0 place-items-center rounded-md text-primary transition-colors hover:bg-primary/10"
              aria-label={`Shopee ${p.name}`}
            >
              <ExternalLinkIcon className="size-3.5" />
            </a>
          )}
        </div>
      ))}
    </div>
  );
}
