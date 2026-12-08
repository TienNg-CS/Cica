"use client";

import { DAYS, daysFor, nightOf, nightType } from "@/lib/cycling";
import type { Issue, Product, Routine } from "@/lib/types";

interface Props {
  routine: Routine;
  products: Record<string, Product>;
  issues: Issue[];
}

const BAD_CODES = new Set(["irritation_overload", "retinoid_aha", "retinoid_bha", "retinoid_bpo", "double_exfoliant"]);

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
    <section className="card" aria-labelledby="week-heading">
      <h2 id="week-heading">Lịch buổi tối trong tuần</h2>
      <p className="small muted" style={{ marginTop: 0 }}>
        Skin cycling: xen kẽ tối dùng hoạt chất mạnh với tối phục hồi để da kịp nghỉ.
      </p>
      <ol className="week-grid">
        {DAYS.map((label, day) => {
          const ids = nightOf(routine, day);
          const type = nightType(ids, products);
          const bad = flagged.has(day) || type.tone === "bad";
          return (
            <li key={label} className={`week-night ${bad ? "night-bad" : `night-${type.tone}`}`}>
              <div className="week-day">{label}</div>
              <div className="week-type">
                {type.label}
                {bad && type.tone !== "bad" && " · cần xem lại"}
              </div>
              <ul>
                {ids.length === 0 && <li className="muted">Trống</li>}
                {ids
                  .filter((id) => !everyNight.includes(id))
                  .map((id) => (
                    <li key={id} title={products[id]?.name}>
                      {products[id]?.name ?? id}
                    </li>
                  ))}
              </ul>
            </li>
          );
        })}
      </ol>
      {everyNight.length > 0 && (
        <p className="small muted" style={{ margin: "10px 0 0" }}>
          Mỗi tối: {everyNight.map((id) => products[id]?.name ?? id).join(", ")}
        </p>
      )}
    </section>
  );
}
