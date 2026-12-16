"use client";

// Home page: what to use today, from the routine and its weekly evening plan (skin cycling).
// Shown when "What to use today" is on in Account > Preferences.

import { CalendarCheckIcon, MoonIcon, SunIcon } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { nightOf, nightType } from "@/lib/cycling";
import { useI18n } from "@/lib/i18n";
import { useMyProducts } from "@/lib/myProducts";
import { useNow } from "@/lib/useNow";
import { Skeleton } from "@/components/ui/skeleton";
import { isUserProductId } from "@/lib/routineIds";
import type { Product, Routine } from "@/lib/types";
import { cn } from "@/lib/utils";

/** Monday = 0 ... Sunday = 6, like the weekly plan. */
export const todayIndex = (date = new Date()) => (date.getDay() + 6) % 7;

export function TodayCard({ routine }: { routine: Routine }) {
  const { t, locale } = useI18n();
  const { byId: mine } = useMyProducts();
  const [catalog, setCatalog] = useState<Record<string, Product>>({});

  const ids = [...new Set([...routine.am, ...routine.pm])];
  const key = ids.join(",");
  useEffect(() => {
    const missing = key.split(",").filter((id) => id && !isUserProductId(id));
    if (!missing.length) return;
    let live = true;
    Promise.allSettled(missing.map((id) => api.product(id))).then((results) => {
      if (!live) return;
      const found: Record<string, Product> = {};
      results.forEach((r) => r.status === "fulfilled" && (found[r.value.id] = r.value));
      setCatalog(found);
    });
    return () => {
      live = false;
    };
  }, [key]);

  const products = { ...catalog, ...mine };
  // "Today" is the browser's day, known only after hydration (the server is in another time zone).
  const now = useNow();
  if (!now) return <Skeleton className="h-48 rounded-xl" data-testid="today-card-loading" />;
  const day = todayIndex(now);
  const night = nightOf(routine, day);
  const type = nightType(night, products);
  const weekday = new Intl.DateTimeFormat(locale, { weekday: "long", day: "numeric", month: "numeric" }).format(now);
  const name = (id: string) => products[id]?.name ?? "…";

  const List = ({ list, empty }: { list: string[]; empty: string }) =>
    list.length ? (
      <ol className="grid min-w-0 gap-2 text-sm">
        {list.map((id, i) => (
          <li key={id} className="flex min-w-0 items-baseline gap-2.5">
            <span className="num w-4 shrink-0 text-right text-xs leading-5 text-muted-foreground">{i + 1}</span>
            <span className="min-w-0 flex-1 break-words leading-snug">{name(id)}</span>
          </li>
        ))}
      </ol>
    ) : (
      <p className="text-sm text-muted-foreground">{empty}</p>
    );

  return (
    <Card data-testid="today-card">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <CalendarCheckIcon className="size-4 text-primary" aria-hidden="true" />
          {t("Hôm nay dùng gì", "Today's routine")}
        </CardTitle>
        <CardDescription className="first-letter:uppercase">{weekday}</CardDescription>
        <CardAction>
          <Link href="/builder" className="text-sm text-primary underline-offset-4 hover:underline">
            {t("Sửa", "Edit")}
          </Link>
        </CardAction>
      </CardHeader>
      <CardContent className="grid min-w-0 gap-4">
        <section aria-label={t("Buổi sáng", "Morning")} className="grid min-w-0 gap-1.5">
          <h3 className="flex items-center gap-1.5 text-xs font-semibold text-muted-foreground">
            <SunIcon className="size-3.5 text-warning" aria-hidden="true" />
            {t("Sáng", "Morning")}
          </h3>
          <List list={routine.am} empty={t("Chưa có bước nào.", "No steps yet.")} />
        </section>
        <section aria-label={t("Tối nay", "Tonight")} className="grid min-w-0 gap-1.5">
          <h3 className="flex flex-wrap items-center gap-1.5 text-xs font-semibold text-muted-foreground">
            <MoonIcon className="size-3.5 text-info" aria-hidden="true" />
            {t("Tối nay", "Tonight")}
            {night.length > 0 && (
              <Badge
                variant="secondary"
                data-testid="today-night-type"
                className={cn(
                  "h-5 text-xs",
                  type.tone === "rest" && "bg-good-soft text-good",
                  type.tone === "active" && "bg-accent text-accent-foreground",
                  type.tone === "bad" && "bg-danger-soft text-danger",
                )}
              >
                {type.label}
              </Badge>
            )}
          </h3>
          <List list={night} empty={t("Không có bước nào tối nay.", "Nothing scheduled tonight.")} />
        </section>
      </CardContent>
    </Card>
  );
}
