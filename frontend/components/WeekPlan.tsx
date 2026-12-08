"use client";

import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { DAYS, daysFor, nightOf, nightType } from "@/lib/cycling";
import type { Issue, Product, Routine } from "@/lib/types";
import { cn } from "@/lib/utils";

interface Props {
  routine: Routine;
  products: Record<string, Product>;
  issues: Issue[];
}

const BAD_CODES = new Set(["irritation_overload", "retinoid_aha", "retinoid_bha", "retinoid_bpo", "double_exfoliant"]);

const TONE = {
  active: "bg-accent text-accent-foreground",
  rest: "bg-good-soft",
  bad: "bg-danger-soft ring-1 ring-danger/50",
} as const;

export function WeekPlan({ routine, products, issues }: Props) {
  // Nights with a serious problem: an evening issue on specific nights, or on every night (days = []).
  const flagged = new Set<number>();
  for (const i of issues) {
    if (i.session !== "pm" || i.severity === "info" || !BAD_CODES.has(i.code)) continue;
    (i.days.length ? i.days : [0, 1, 2, 3, 4, 5, 6]).forEach((d) => flagged.add(d));
  }
  // Products used every night are listed once under the grid, so each night shows what is special about it.
  const everyNight = routine.pm.filter((id) => daysFor(routine, id).length === 7);

  return (
    <Card aria-labelledby="week-heading">
      <CardHeader>
        <CardTitle id="week-heading">Lịch buổi tối trong tuần</CardTitle>
        <CardDescription>Xen kẽ tối dùng hoạt chất mạnh với tối phục hồi để da kịp nghỉ.</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-3">
        <ol className="grid grid-cols-2 gap-1.5 sm:grid-cols-4 xl:grid-cols-7">
          {DAYS.map((label, day) => {
            const ids = nightOf(routine, day);
            const type = nightType(ids, products);
            const bad = flagged.has(day) || type.tone === "bad";
            return (
              <li key={label} data-testid="week-night" className={cn("min-w-0 rounded-lg p-2.5 text-xs", bad ? TONE.bad : TONE[type.tone])}>
                <p className="text-sm font-bold">{label}</p>
                <p data-testid="week-type" className={cn("font-semibold", bad ? "text-danger" : type.tone === "rest" ? "text-good" : "")}>
                  {type.label}
                  {bad && type.tone !== "bad" && ", cần xem lại"}
                </p>
                <ul className="mt-1.5 grid gap-0.5 leading-snug">
                  {ids.length === 0 && <li className="text-muted-foreground">Trống</li>}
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
          <p className="text-xs text-muted-foreground">Mỗi tối: {everyNight.map((id) => products[id]?.name ?? id).join(", ")}</p>
        )}
      </CardContent>
    </Card>
  );
}
