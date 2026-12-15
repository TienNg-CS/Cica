"use client";

import { DropletIcon, LeafIcon, SparklesIcon } from "lucide-react";
import type { ReactNode } from "react";

import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

/** Signature landing-style trust pill with botanical icon triad. */
export function BotanicalPill({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cn(
        "inline-flex w-fit items-center gap-2.5 rounded-full border border-foreground/15 bg-card/80 py-1 pr-3.5 pl-1 text-xs font-medium text-foreground/80 shadow-[0_1px_2px_rgba(20,35,27,0.03)] backdrop-blur-sm",
        className,
      )}
    >
      <span className="flex -space-x-1.5" aria-hidden="true">
        <span className="grid size-6 place-items-center rounded-full bg-primary text-primary-foreground ring-2 ring-background">
          <LeafIcon className="size-3" />
        </span>
        <span className="grid size-6 place-items-center rounded-full bg-[#d2bd88] text-[#1c4d38] ring-2 ring-background">
          <DropletIcon className="size-3" />
        </span>
        <span className="grid size-6 place-items-center rounded-full bg-accent text-accent-foreground ring-2 ring-background">
          <SparklesIcon className="size-3" />
        </span>
      </span>
      <span>{children}</span>
    </span>
  );
}

/** Editorial page header bringing /welcome's Fraunces display typography into app screens. */
export function EditorialHeader({
  eyebrow,
  title,
  accent,
  description,
  actions,
  className,
}: {
  eyebrow?: ReactNode;
  title: string;
  accent?: string;
  description?: ReactNode;
  actions?: ReactNode;
  className?: string;
}) {
  return (
    <header
      className={cn(
        "flex flex-col justify-between gap-5 pb-2 md:flex-row md:items-end",
        className,
      )}
    >
      <div className="max-w-2xl">
        {eyebrow && <div className="mb-3">{eyebrow}</div>}
        <h1 className="font-serif text-3xl leading-[1.08] font-light tracking-[-0.035em] text-foreground sm:text-[2.45rem]">
          {title}
          {accent && (
            <>
              {" "}
              <span className="font-sans font-medium tracking-[-0.03em] text-primary">
                {accent}
              </span>
            </>
          )}
        </h1>
        {description && (
          <p className="mt-2.5 text-sm leading-relaxed text-muted-foreground sm:text-[15px]">
            {description}
          </p>
        )}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
    </header>
  );
}

const ZONE_PATHS = {
  tzone:
    "M160 116 C148 110 148 92 168 84 C205 70 300 58 382 60 C406 61 415 70 415 92 C415 130 418 172 404 196 C394 212 366 214 348 198 C330 182 318 150 300 134 C284 121 260 118 230 118 C200 118 178 120 160 116 Z",
  cheek:
    "M114 244 C124 235 148 237 170 249 C192 261 222 270 252 270 C274 270 292 276 282 292 C270 308 240 320 210 333 C186 344 160 342 140 328 C120 313 107 290 107 266 C107 256 109 249 114 244 Z",
  lower:
    "M168 405 C182 412 177 440 175 462 C174 484 196 500 226 508 C254 516 278 528 274 546 C270 562 236 561 206 556 C170 550 128 534 110 506 C96 484 98 450 112 430 C126 412 150 400 168 405 Z",
} as const;

/**
 * Interactive visual skin map reusing the landing page's skin-report portrait and dashed zones.
 * Highlights forehead/T-zone, upper cheek, or lower cheek based on live skin type & concerns.
 */
export function SkinMapVisual({
  skinType,
  concerns = [],
  className,
}: {
  skinType?: string | null;
  concerns?: string[];
  className?: string;
}) {
  const { t } = useI18n();
  const hasTzone =
    skinType === "oily" ||
    skinType === "combination" ||
    concerns.some((c) => ["oiliness", "acne", "pores"].includes(c));
  const hasCheek =
    skinType === "dry" ||
    concerns.some((c) => ["dark_spots", "dullness", "aging", "dehydration"].includes(c));
  const hasLower =
    concerns.some((c) => ["acne", "redness", "pores", "sensitivity"].includes(c));

  const activeAll = !hasTzone && !hasCheek && !hasLower;

  return (
    <div
      className={cn(
        "relative overflow-hidden rounded-3xl border border-foreground/8 bg-[#f1f3ec] p-3 shadow-[0_8px_30px_rgba(20,35,27,0.05)] dark:bg-card",
        className,
      )}
    >
      <div className="relative mx-auto aspect-[417/520] w-full max-w-[260px] overflow-hidden rounded-2xl">
        <img
          src="/landing/skin-report.webp"
          alt={t("Sơ đồ vùng da minh họa", "Illustrative skin zone map")}
          className="h-full w-full object-cover object-top"
        />
        <svg
          viewBox="0 0 417 583"
          className="pointer-events-none absolute inset-0 h-full w-full"
          aria-hidden="true"
        >
          {(activeAll || hasTzone) && (
            <path
              d={ZONE_PATHS.tzone}
              fill="rgba(225,255,175,0.22)"
              stroke="#ffffff"
              strokeWidth="2.5"
              strokeDasharray="7 7"
            />
          )}
          {(activeAll || hasCheek) && (
            <path
              d={ZONE_PATHS.cheek}
              fill="rgba(207,233,220,0.28)"
              stroke="#ffffff"
              strokeWidth="2.5"
              strokeDasharray="7 7"
            />
          )}
          {(activeAll || hasLower) && (
            <path
              d={ZONE_PATHS.lower}
              fill="rgba(210,189,136,0.24)"
              stroke="#ffffff"
              strokeWidth="2.5"
              strokeDasharray="7 7"
            />
          )}
        </svg>
        <div className="absolute inset-x-2.5 bottom-2.5 flex items-center justify-between rounded-full bg-background/85 px-3 py-1.5 text-[11px] font-medium text-foreground backdrop-blur-md">
          <span className="inline-flex items-center gap-1.5">
            <span className="size-1.5 rounded-full bg-primary" />
            {t("Bản đồ vùng da", "Live skin map")}
          </span>
          <span className="text-muted-foreground">
            {concerns.length > 0
              ? t(`${concerns.length} mối lo`, `${concerns.length} concerns`)
              : t("Cập nhật theo hồ sơ", "Synced to profile")}
          </span>
        </div>
      </div>
    </div>
  );
}
