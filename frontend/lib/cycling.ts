// Weekly evening schedule (skin cycling) helpers. Mirrors backend/app/scoring/schedule.py.

import { getLang } from "./i18n";
import { CATEGORY_RANK, type Fix, type Issue, type Product, type Routine } from "./types";

const DAY_NAMES = {
  vi: ["T2", "T3", "T4", "T5", "T6", "T7", "CN"],
  en: ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
};
/** Short weekday name, Monday = 0, in the current language. */
export const dayName = (d: number) => DAY_NAMES[getLang()][d];
export const ALL_DAYS = [0, 1, 2, 3, 4, 5, 6];

const NIGHT_ACTIVES = ["retinoid", "aha", "bha", "benzoyl_peroxide"];
const EXFOLIANTS = ["aha", "bha"];

/** Issue codes that mean two products should not be used together. */
export const CONFLICT_CODES = new Set([
  "retinoid_aha",
  "retinoid_bha",
  "retinoid_bpo",
  "retinoid_vitc",
  "retinoid_pha",
  "double_exfoliant",
  "vitc_acid",
  "bpo_vitc",
  "bpo_acid",
  "sulfur_drying",
  "duplicate_active",
]);

/** True for a conflict between two products. The backend reads every pair from the AI advisor's
 * interaction matrix: well-known pairs keep the codes above, all others are `conflict_<a>_<b>`. */
export function isConflictCode(code: string): boolean {
  return CONFLICT_CODES.has(code) || code.startsWith("conflict_");
}

export function daysFor(routine: Routine, id: string): number[] {
  return routine.pm_days?.[id] ?? ALL_DAYS;
}

export function nightOf(routine: Routine, day: number): string[] {
  return routine.pm.filter((id) => daysFor(routine, id).includes(day));
}

export function daysText(days: number[]): string {
  if (days.length === 0 || days.length === 7) return getLang() === "en" ? "every evening" : "mỗi tối";
  return [...days].sort((a, b) => a - b).map(dayName).join(", ");
}

/** Set the nights for one evening product; "every night" is stored as no entry. */
export function withDays(routine: Routine, id: string, days: number[]): Routine {
  const next = { ...(routine.pm_days ?? {}) };
  const sorted = [...new Set(days)].sort((a, b) => a - b);
  if (sorted.length === 7) delete next[id];
  else next[id] = sorted;
  return { ...routine, pm_days: next };
}

/** Drop schedules of products no longer in the evening routine. */
export function cleanDays(routine: Routine): Routine {
  if (!routine.pm_days) return routine;
  const kept = Object.fromEntries(Object.entries(routine.pm_days).filter(([id]) => routine.pm.includes(id)));
  return { ...routine, pm_days: kept };
}

export function applyFix(routine: Routine, fix: Fix, products: Record<string, Product>): Routine {
  let next: Routine = { ...routine, am: [...routine.am], pm: [...routine.pm], pm_days: { ...(routine.pm_days ?? {}) } };
  const rank = (id: string) => (products[id] ? CATEGORY_RANK[products[id].category] : 99);
  for (const id of fix.move_to_pm) {
    next.am = next.am.filter((x) => x !== id);
    if (!next.pm.includes(id)) {
      let at = next.pm.length;
      while (at > 0 && rank(next.pm[at - 1]) > rank(id)) at--;
      next.pm.splice(at, 0, id);
    }
  }
  for (const id of fix.move_to_am ?? []) {
    next.pm = next.pm.filter((x) => x !== id);
    delete next.pm_days?.[id];
    if (!next.am.includes(id)) {
      let at = next.am.length;
      while (at > 0 && rank(next.am[at - 1]) > rank(id)) at--;
      next.am.splice(at, 0, id);
    }
  }
  for (const [id, days] of Object.entries(fix.pm_days)) next = withDays(next, id, days);
  for (const id of fix.remove ?? []) {
    next.am = next.am.filter((x) => x !== id);
    next.pm = next.pm.filter((x) => x !== id);
    delete next.pm_days?.[id];
  }
  return cleanDays(next);
}

function hasAny(product: Product | undefined, actives: string[]): boolean {
  return !!product && product.category !== "cleanser" && product.category !== "makeup_remover" &&
    product.active_classes.some((a) => actives.includes(a));
}

const PATTERN_4 = [0, 1, 4, 5]; // T2 exfoliate, T3 retinoid, T4-T5 recover, T6 exfoliate, T7 retinoid, CN recover

/** Classic skin cycling: strong-active products spread over 4 nights, exfoliants first, the rest every night. */
export function classicCycling(routine: Routine, products: Record<string, Product>): Routine {
  const strong = routine.pm.filter((id) => hasAny(products[id], NIGHT_ACTIVES));
  strong.sort((a, b) => Number(!hasAny(products[a], EXFOLIANTS)) - Number(!hasAny(products[b], EXFOLIANTS)));
  let next: Routine = { ...routine, pm_days: {} };
  if (strong.length === 0) return next;
  const plan: Record<string, number[]> = Object.fromEntries(strong.map((id) => [id, []]));
  PATTERN_4.forEach((day, i) => plan[strong[i % strong.length]].push(day));
  for (const [id, days] of Object.entries(plan)) next = withDays(next, id, days);
  return next;
}

export type NightType = { label: string; tone: "active" | "rest" | "bad" };

export function nightType(ids: string[], products: Record<string, Product>): NightType {
  const list = ids.map((id) => products[id]);
  const retinoid = list.some((p) => hasAny(p, ["retinoid"]));
  const exfoliant = list.some((p) => hasAny(p, EXFOLIANTS));
  const bpo = list.some((p) => hasAny(p, ["benzoyl_peroxide"]));
  const en = getLang() === "en";
  if (retinoid && (exfoliant || bpo)) return { label: en ? "Too many actives" : "Quá nhiều hoạt chất", tone: "bad" };
  if (retinoid) return { label: "Retinoid", tone: "active" };
  if (exfoliant) return { label: en ? "Exfoliation" : "Tẩy da chết", tone: "active" };
  if (bpo) return { label: en ? "Acne (BPO)" : "Trị mụn (BPO)", tone: "active" };
  return { label: en ? "Recovery" : "Phục hồi", tone: "rest" };
}

/** Conflict issues that involve a product in a session, for highlighting. */
/** Issues about one product being used at the wrong time, shown on that product's card. */
const ITEM_TIMING_CODES = new Set(["retinoid_am", "aha_am", "irritation_overload", "sunscreen_pm", "makeup_remover_am"]);

export function conflictsFor(issues: Issue[], id: string, session: "am" | "pm"): Issue[] {
  return issues.filter(
    (i) =>
      i.product_ids.includes(id) &&
      // An allergy applies wherever the product is used.
      (i.code === "allergen" ||
        (i.session === session &&
          (isConflictCode(i.code) || ITEM_TIMING_CODES.has(i.code)))),
  );
}

/** One short line for a routine item; the full explanation stays in the score panel. */
export function shortConflict(issue: Issue, id: string, products: Record<string, Product>): string {
  const others = issue.product_ids.filter((x) => x !== id).map((x) => products[x]?.name ?? x).join(", ");
  if (issue.code === "allergen") {
    return getLang() === "en" ? "Contains something on your allergy/avoid list." : "Chứa thành phần bạn dị ứng hoặc cần tránh.";
  }
  if (getLang() === "en") {
    const when = issue.session === "am" ? "morning" : issue.days.length ? `evenings ${daysText(issue.days)}` : "every evening";
    switch (issue.code) {
      case "retinoid_am":
        return "Retinoids break down in sunlight; use it in the evening.";
      case "aha_am":
        return "AHA makes skin sun-sensitive; use it in the evening.";
      case "sunscreen_pm":
        return "Sunscreen does nothing at night; use it in the morning.";
      case "makeup_remover_am":
        return "Nothing to remove in the morning; use it in the evening.";
      case "irritation_overload":
        return others ? `With ${others} (${when}): too many irritating products.` : `Too many irritating products (${when}).`;
      case "duplicate_active":
        return `Same active as ${others} (${when}).`;
      default:
        return `Conflicts with ${others} (${when}).`;
    }
  }
  const when = issue.session === "am" ? "buổi sáng" : issue.days.length ? `tối ${daysText(issue.days)}` : "mỗi tối";
  switch (issue.code) {
    case "retinoid_am":
      return "Retinoid kém bền dưới nắng, nên dùng buổi tối.";
    case "aha_am":
      return "AHA làm da nhạy nắng, nên dùng buổi tối.";
    case "sunscreen_pm":
      return "Buổi tối không có nắng, kem chống nắng chỉ dùng buổi sáng.";
    case "makeup_remover_am":
      return "Buổi sáng chưa có gì để tẩy trang, nên dùng buổi tối.";
    case "irritation_overload":
      return others ? `Cùng ${when} với ${others}: quá nhiều chất dễ kích ứng.` : `Quá nhiều chất dễ kích ứng ${when}.`;
    case "duplicate_active":
      return `Trùng hoạt chất với ${others} (${when}).`;
    default:
      return `Xung đột với ${others} (${when}).`;
  }
}
