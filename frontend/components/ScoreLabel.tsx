"use client";

// The signature element: the routine score set like the ingredient / facts panel on a
// cosmetics box. Heavy rules, one big number, one line per criterion.

import { ChevronDownIcon } from "lucide-react";
import { useEffect, useRef, useState, type ReactNode } from "react";

import { formatVnd } from "@/lib/api";
import { LEVEL_BAR, LEVEL_TEXT, level } from "@/lib/score";
import type { CriterionScore } from "@/lib/types";
import { cn } from "@/lib/utils";
import { useI18n } from "@/lib/i18n";
import { Collapse } from "@/components/motion";

function useCountUp(target: number): number {
  const [value, setValue] = useState(target);
  const from = useRef(target);
  useEffect(() => {
    const reduce = typeof window !== "undefined" && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reduce || from.current === target) {
      from.current = target;
      setValue(target);
      return;
    }
    const start = performance.now();
    const begin = from.current;
    let frame = 0;
    const tick = (now: number) => {
      const t = Math.min(1, (now - start) / 600);
      const eased = 1 - (1 - t) ** 3;
      setValue(Math.round(begin + (target - begin) * eased));
      if (t < 1) frame = requestAnimationFrame(tick);
      else from.current = target;
    };
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, [target]);
  return value;
}

interface Props {
  title?: string;
  total: number;
  grade: string;
  criteria: CriterionScore[];
  costVnd?: number;
  busy?: boolean;
  footnote?: ReactNode;
  /** Let people open each criterion to read why it scored that way. */
  expandable?: boolean;
  className?: string;
}

export function ScoreLabel({
  title,
  total,
  grade,
  criteria,
  costVnd,
  busy,
  footnote,
  expandable = true,
  className,
}: Props) {
  const { t } = useI18n();
  title ??= t("Điểm routine", "Routine score");
  const shown = useCountUp(total);
  const lvl = level(total);
  const [open, setOpen] = useState<string | null>(null);

  return (
    <section
      aria-label={title}
      aria-busy={busy}
      className={cn(
        "rounded-3xl border border-foreground/10 bg-card px-5 pt-5 pb-5 text-card-foreground shadow-[0_2px_6px_rgba(20,35,27,0.03),0_14px_32px_rgba(20,35,27,0.04)]",
        className,
      )}
    >
      <div className="flex items-center justify-between gap-3">
        <span className="inline-flex items-center gap-2 text-xs font-semibold tracking-[0.06em] text-muted-foreground uppercase">
          <span className="size-2 rounded-full bg-primary" aria-hidden="true" />
          {title}
        </span>
        {busy && <span className="rounded-full bg-secondary px-2.5 py-0.5 text-xs text-secondary-foreground">{t("Đang tính…", "Calculating…")}</span>}
      </div>

      <div className="mt-4 flex items-end justify-between gap-4 border-b border-foreground/10 pb-4">
        <p className="leading-none">
          <span data-testid="score-total" className={cn("num font-serif text-6xl font-light tracking-[-0.04em]", LEVEL_TEXT[lvl])}>
            {shown}
          </span>
          <span className="num ml-1 text-base font-medium text-muted-foreground">/100</span>
        </p>
        <div className="text-right">
          <p data-testid="score-grade" className="font-serif text-xl font-normal tracking-tight">
            {grade}
          </p>
          {costVnd !== undefined && (
            <p className="num mt-0.5 text-xs text-muted-foreground">{t("Tổng chi phí", "Total cost")} {formatVnd(costVnd)}</p>
          )}
        </div>
      </div>

      {criteria.length > 0 && (
        <>
          <div className="mt-3 flex justify-between py-1 text-[11px] font-semibold tracking-[0.04em] text-muted-foreground uppercase">
            <span>{t("Tiêu chí", "Criterion")}</span>
            <span>{t("Tỷ trọng · Điểm", "Weight · Score")}</span>
          </div>
          <ul className="divide-y divide-foreground/8">
            {criteria.map((c) => {
              const l = level(c.score);
              const expanded = open === c.key;
              const row = (
                <>
                  <span className="flex min-w-0 items-center gap-1.5">
                    <span className="truncate font-medium">{c.label}</span>
                    {expandable && (
                      <ChevronDownIcon
                        className={cn("size-3.5 shrink-0 text-muted-foreground transition-transform", expanded && "rotate-180")}
                        aria-hidden="true"
                      />
                    )}
                  </span>
                  <span className="flex items-center gap-3">
                    <span className="num w-9 text-right text-xs text-muted-foreground">{Math.round(c.weight * 100)}%</span>
                    <span className={cn("num w-8 text-right font-semibold", LEVEL_TEXT[l])}>{c.score}</span>
                  </span>
                </>
              );
              return (
                <li key={c.key} data-criterion={c.key}>
                  {expandable ? (
                    <button
                      type="button"
                      onClick={() => setOpen(expanded ? null : c.key)}
                      aria-expanded={expanded}
                      className="flex w-full items-center justify-between gap-3 py-2 text-left text-sm outline-none focus-visible:bg-muted"
                    >
                      {row}
                    </button>
                  ) : (
                    <div className="flex items-center justify-between gap-3 py-2 text-sm">{row}</div>
                  )}
                  <div className="mb-2 h-1 overflow-hidden rounded-full bg-muted" aria-hidden="true">
                    <div className={cn("h-full rounded-full transition-[width] duration-500", LEVEL_BAR[l])} style={{ width: `${c.score}%` }} />
                  </div>
                  <Collapse open={expanded}>
                    <ul className="mb-3 list-disc space-y-1 pl-5 text-xs leading-relaxed text-muted-foreground">
                      {c.reasons.map((r) => (
                        <li key={r}>{r}</li>
                      ))}
                    </ul>
                  </Collapse>
                </li>
              );
            })}
          </ul>
          <div className="mt-1 h-2 bg-foreground" />
        </>
      )}

      {footnote && <div className="pt-2 text-xs leading-snug text-muted-foreground">{footnote}</div>}
    </section>
  );
}
