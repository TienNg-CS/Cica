"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { ALL_DAYS, dayName, daysFor, isConflictCode, nightOf, nightType } from "@/lib/cycling";
import type { Issue, Product, Routine } from "@/lib/types";
import { cn } from "@/lib/utils";
import { useI18n } from "@/lib/i18n";

interface Props {
  routine: Routine;
  products: Record<string, Product>;
  issues: Issue[];
}

const BAD_CODES = new Set(["irritation_overload", "double_exfoliant"]);

/** A night is marked when it overloads the skin or holds a pair the interaction matrix says to avoid ("X"). */
function badNight(i: Issue): boolean {
  return BAD_CODES.has(i.code) || (i.severity === "danger" && isConflictCode(i.code));
}

const TONE = {
  active: "bg-accent text-accent-foreground",
  rest: "bg-good-soft",
  bad: "bg-danger-soft ring-1 ring-danger/50",
} as const;

export function WeekPlan({ routine, products, issues }: Props) {
  // Nights with a serious problem: an evening issue on specific nights, or on every night (days = []).
  const flagged = new Set<number>();
  for (const i of issues) {
    if (i.session !== "pm" || i.severity === "info" || !badNight(i)) continue;
    (i.days.length ? i.days : [0, 1, 2, 3, 4, 5, 6]).forEach((d) => flagged.add(d));
  }
  // Products used every night are listed once under the grid, so each night shows what is special about it.
  const everyNight = routine.pm.filter((id) => daysFor(routine, id).length === 7);
  const { t } = useI18n();

  return (
    <Card aria-labelledby="week-heading">
      <CardHeader>
        <CardTitle id="week-heading">{t("Lịch buổi tối trong tuần", "Weekly evening plan")}</CardTitle>
        <CardDescription>{t("Xen kẽ tối dùng hoạt chất mạnh với tối phục hồi để da kịp nghỉ.", "Alternate strong-active nights with recovery nights so your skin can rest.")}</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        <ol className="grid grid-cols-2 gap-1.5 sm:grid-cols-4 xl:grid-cols-7">
          {ALL_DAYS.map((day) => {
            const label = dayName(day);
            const ids = nightOf(routine, day);
            const type = nightType(ids, products);
            const bad = flagged.has(day) || type.tone === "bad";
            return (
              <li key={label} data-testid="week-night" className={cn("min-w-0 rounded-lg p-2.5 text-xs", bad ? TONE.bad : TONE[type.tone])}>
                <p className="text-sm font-bold">{label}</p>
                <p data-testid="week-type" className={cn("font-semibold", bad ? "text-danger" : type.tone === "rest" ? "text-good" : "")}>
                  {type.label}
                  {bad && type.tone !== "bad" && t(", cần xem lại", ", needs a look")}
                </p>
                <ul className="mt-1.5 grid gap-0.5 leading-snug">
                  {ids.length === 0 && <li className="text-muted-foreground">{t("Trống", "Empty")}</li>}
                  {ids
                    .filter((id) => !everyNight.includes(id))
                    .map((id) => (
                      <li key={id} className="break-words">
                        {products[id]?.name ?? id}
                      </li>
                    ))}
                </ul>
              </li>
            );
          })}
        </ol>
        {everyNight.length > 0 && (
          <p className="text-xs text-muted-foreground">{t("Mỗi tối", "Every evening")}: {everyNight.map((id) => products[id]?.name ?? id).join(", ")}</p>
        )}
      </CardContent>
    </Card>
  );
}
