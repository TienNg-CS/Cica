// Products a customer added themselves have ids starting with "u-" (backend USER_PRODUCT_PREFIX).
// Only type imports here, so `node --test` can run this file without a bundler.
import type { Routine } from "./types";

export const USER_PRODUCT_PREFIX = "u-";

export function isUserProductId(id: string): boolean {
  return id.startsWith(USER_PRODUCT_PREFIX);
}

/** Remove the customer's own products that no longer exist (deleted, or on another device).
 *  Catalog ids are left alone. Returns the same object when nothing changes. */
export function pruneUserIds(routine: Routine, known: ReadonlySet<string>): Routine {
  const keep = (id: string) => !isUserProductId(id) || known.has(id);
  const gone = [...routine.am, ...routine.pm, ...Object.keys(routine.pm_days ?? {})].some((id) => !keep(id));
  if (!gone) return routine;
  const next: Routine = { am: routine.am.filter(keep), pm: routine.pm.filter(keep) };
  if (routine.pm_days) {
    next.pm_days = Object.fromEntries(Object.entries(routine.pm_days).filter(([id]) => keep(id)));
  }
  return next;
}

/**
 * The ids a 422 from /score names, when every one of them is the person's own product: those were
 * most likely deleted on another device, so the caller refreshes the list instead of showing an error.
 * Any other 422 (catalog ids, bad profile fields) gives [].
 */
export function staleUserIds(detail: unknown): string[] {
  const ids = detail && typeof detail === "object" && !Array.isArray(detail) ? (detail as { unknown_ids?: unknown }).unknown_ids : null;
  if (!Array.isArray(ids) || ids.length === 0) return [];
  return ids.every((id) => typeof id === "string" && isUserProductId(id)) ? (ids as string[]) : [];
}
