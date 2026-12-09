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
