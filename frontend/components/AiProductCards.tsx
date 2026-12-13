"use client";

import { AlertTriangleIcon, ExternalLinkIcon, FlaskConicalIcon, MoonIcon, PlusIcon, SearchIcon, ShoppingBagIcon, SparklesIcon, SunIcon } from "lucide-react";
import Link from "next/link";

import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { formatVnd } from "@/lib/api";
import { builderAddUrl } from "@/lib/builderSync";
import { useI18n } from "@/lib/i18n";
import { useMeta } from "@/lib/meta";
import type { AiProductCardData } from "@/lib/types";
import { cn } from "@/lib/utils";

function fitBadgeStyle(score: number): string {
  if (score >= 80) return "border-emerald-500/40 bg-emerald-500/10 text-emerald-700 dark:text-emerald-300";
  if (score >= 60) return "border-amber-500/40 bg-amber-500/10 text-amber-700 dark:text-amber-300";
  return "border-destructive/40 bg-destructive/10 text-destructive";
}

export function AiProductCards({ products }: { products: AiProductCardData[] }) {
  const { t } = useI18n();
  const { label } = useMeta();
  if (!products.length) return null;

  return (
    <div className="grid w-full max-w-[96%] gap-2.5 sm:grid-cols-2" data-testid="ai-product-cards">
      {products.map((p) => (
        <div
          key={p.id}
          className="flex flex-col justify-between gap-2.5 rounded-xl border bg-card p-3 text-xs shadow-xs transition-colors hover:border-primary/40"
        >
          <div className="flex items-start gap-2.5">
            {p.image_url ? (
              <img
                src={p.image_url}
                alt={p.name}
                loading="lazy"
                className="size-14 shrink-0 rounded-lg border bg-white object-contain p-0.5"
              />
            ) : (
              <span className="grid size-14 shrink-0 place-items-center rounded-lg border bg-muted text-muted-foreground">
                <ShoppingBagIcon className="size-5" />
              </span>
            )}

            <div className="min-w-0 flex-1">
              <div className="flex items-start justify-between gap-1.5">
                <span className="truncate font-semibold text-primary">{p.brand}</span>
                <div className="flex shrink-0 items-center gap-1">
                  {typeof p.dupe_similarity === "number" && (
                    <Badge
                      variant="outline"
                      className="num gap-0.5 border-violet-500/40 bg-violet-500/10 px-1.5 py-0 text-[11px] font-semibold text-violet-700 dark:text-violet-300"
                    >
                      <SparklesIcon className="size-2.5" />
                      {t(`Dupe ${p.dupe_similarity}%`, `Dupe ${p.dupe_similarity}%`)}
                    </Badge>
                  )}
                  <Badge variant="outline" className={cn("num px-1.5 py-0 text-[11px] font-semibold", fitBadgeStyle(p.fit_score))}>
                    {t(`Hợp da ${p.fit_score}%`, `${p.fit_score}% Match`)}
                  </Badge>
                </div>
              </div>
              <p className="mt-0.5 line-clamp-2 font-medium leading-snug text-foreground">{p.name}</p>
              <div className="mt-1 flex flex-wrap items-center gap-1.5 text-muted-foreground">
                <span className="num font-semibold text-foreground">
                  {p.price_vnd ? formatVnd(p.price_vnd) : t("Chưa có giá", "N/A")}
                </span>
                {typeof p.price_savings_vnd === "number" && p.price_savings_vnd > 0 && (
                  <span className="num rounded bg-emerald-500/12 px-1.5 py-0.5 text-[10px] font-semibold text-emerald-700 dark:text-emerald-300">
                    {t(`Tiết kiệm ${formatVnd(p.price_savings_vnd)}`, `Save ${formatVnd(p.price_savings_vnd)}`)}
                  </span>
                )}
                {p.size && <span>• {p.size}</span>}
                <span>• {p.category_label}</span>
              </div>
            </div>
          </div>

          <div className="grid gap-1.5">
            {(p.texture || p.active_classes.length > 0 || p.inci_count > 0) && (
              <div className="flex flex-wrap gap-1">
                {p.texture && (
                  <Badge variant="outline" className="border-primary/30 bg-primary/5 px-1.5 py-0 text-[11px] font-medium text-primary">
                    {label("textures", p.texture)}
                  </Badge>
                )}
                {p.active_classes.slice(0, 3).map((act) => (
                  <Badge key={act} variant="secondary" className="px-1.5 py-0 text-[11px]">
                    {act}
                  </Badge>
                ))}
                {p.inci_count > 0 && (
                  <Badge variant="outline" className="gap-1 px-1.5 py-0 text-[11px] text-muted-foreground">
                    <FlaskConicalIcon className="size-2.5" />
                    {t(`${p.inci_count} INCI`, `${p.inci_count} INCI`)}
                  </Badge>
                )}
              </div>
            )}

            {p.shared_ingredients && p.shared_ingredients.length > 0 && (
              <p className="line-clamp-1 text-[11px] font-medium text-violet-700 dark:text-violet-300">
                {t("Chung INCI:", "Shared INCI:")} {p.shared_ingredients.slice(0, 3).join(", ")}
              </p>
            )}

            {p.fit_reasons.length > 0 && (
              <p className="line-clamp-2 text-[11px] leading-relaxed text-muted-foreground">
                {p.fit_reasons.join(" • ")}
              </p>
            )}

            {p.allergen_warnings.length > 0 && (
              <div className="flex items-start gap-1 rounded-lg border border-destructive/30 bg-destructive/10 px-2 py-1 text-[11px] text-destructive">
                <AlertTriangleIcon className="mt-0.5 size-3 shrink-0" />
                <span>{p.allergen_warnings.join(" • ")}</span>
              </div>
            )}

            {p.allergen_warnings.length === 0 && p.flag_labels.length > 0 && (
              <p className="text-[11px] text-amber-700 dark:text-amber-300">
                ⚠ {p.flag_labels.join(" • ")}
              </p>
            )}
          </div>

          <div className="grid gap-1.5 border-t pt-2">
            <div className="flex items-center gap-1.5">
              <Button asChild size="sm" variant="outline" className="h-7 flex-1 text-xs">
                <Link href={builderAddUrl(p.id, "am")}>
                  <PlusIcon className="size-3" />
                  <SunIcon className="size-3 text-warning" />
                  {t("Sáng", "AM")}
                </Link>
              </Button>
              <Button asChild size="sm" variant="outline" className="h-7 flex-1 text-xs">
                <Link href={builderAddUrl(p.id, "pm")}>
                  <PlusIcon className="size-3" />
                  <MoonIcon className="size-3 text-info" />
                  {t("Tối", "PM")}
                </Link>
              </Button>
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              <Button asChild size="sm" variant="outline" className="h-7 flex-1 text-xs">
                <Link href={`/products?q=${encodeURIComponent(`${p.brand} ${p.name}`.slice(0, 60))}`}>
                  <SearchIcon className="size-3" />
                  {t("Xem INCI", "View INCI")}
                </Link>
              </Button>
              {p.shopee_url && (
                <Button asChild size="sm" variant="secondary" className="h-7 flex-1 text-xs">
                  <a href={p.shopee_url} target="_blank" rel="noopener noreferrer">
                    Shopee
                    <ExternalLinkIcon className="size-3" />
                  </a>
                </Button>
              )}
            </div>
          </div>
        </div>
      ))}
    </div>
  );
}
