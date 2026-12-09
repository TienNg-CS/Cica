// Drag and drop in the routine builder: drag a product from the list into the morning or
// evening, or drag a routine step to reorder it or move it to the other session.

import type { Product, Routine, Session } from "./types";
import { cleanDays } from "./cycling";

export type DragItem =
  | { kind: "new"; product: Product }
  | { kind: "step"; session: Session; id: string; product?: Product };

export interface DropTarget {
  session: Session;
  /** Position in the session's list, counted without the step being dragged. */
  index: number;
}

export const dragId = (item: DragItem) => (item.kind === "new" ? item.product.id : item.id);

/** Where in a column the pointer is: the number of other steps whose middle is above it. */
export function indexAt(session: Session, pointerY: number, skipId: string | null): number {
  const rows = document.querySelectorAll<HTMLElement>(`[data-drop-column="${session}"] [data-step-id]`);
  let index = 0;
  rows.forEach((row) => {
    if (row.dataset.stepId === skipId) return;
    const r = row.getBoundingClientRect();
    if (r.top + r.height / 2 < pointerY) index++;
  });
  return index;
}

/** The routine after dropping `item` at `target`; unchanged when the product is already there. */
export function dropInto(routine: Routine, item: DragItem, target: DropTarget): Routine {
  const id = dragId(item);
  const from = item.kind === "step" ? item.session : null;
  if (isDuplicate(routine, item, target) || isSamePlace(routine, item, target)) return routine;
  let next: Routine = { ...routine };
  if (from && from !== target.session) next[from] = next[from].filter((x) => x !== id);
  const list = next[target.session].filter((x) => x !== id);
  list.splice(Math.max(0, Math.min(target.index, list.length)), 0, id);
  next[target.session] = list;
  next = cleanDays(next);
  return next;
}

/** True when the product is already in the target session (dropping it there again is refused). */
export function isDuplicate(routine: Routine, item: DragItem, target: DropTarget): boolean {
  const from = item.kind === "step" ? item.session : null;
  return from !== target.session && routine[target.session].includes(dragId(item));
}

/** True when a step is dropped back where it already was. */
export function isSamePlace(routine: Routine, item: DragItem, target: DropTarget): boolean {
  return item.kind === "step" && item.session === target.session && routine[item.session].indexOf(item.id) === target.index;
}
