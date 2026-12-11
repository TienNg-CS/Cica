import type { AiRoutineCardData, Session } from "./types";

/** Build a Routine Builder URL that adds one catalog/user product directly into AM or PM. */
export function builderAddUrl(productId: string, session: Session): string {
  const params = new URLSearchParams({ add: productId, session });
  return `/builder?${params.toString()}`;
}

/** Collect unique top-1 AI product suggestions per session for pre-filling a Routine Frame. */
export function collectFrameProductIds(card: AiRoutineCardData): { am: string[]; pm: string[] } {
  const am: string[] = [];
  const pm: string[] = [];

  for (const step of card.sessions["AM"] ?? []) {
    const id = step.suggested_products?.[0]?.id;
    if (id && !am.includes(id)) am.push(id);
  }
  for (const key of ["PM1", "PM2", "PM3", "PM4"]) {
    for (const step of card.sessions[key] ?? []) {
      const id = step.suggested_products?.[0]?.id;
      if (id && !pm.includes(id)) pm.push(id);
    }
  }
  return { am, pm };
}

/** Build a `/builder?frame=...` URL carrying the AI card's suggested AM/PM product picks. */
export function builderFrameUrl(builderPath: string, card: AiRoutineCardData): string {
  const { am, pm } = collectFrameProductIds(card);
  if (am.length === 0 && pm.length === 0) return builderPath;
  const [path, rawQuery = ""] = builderPath.split("?");
  const params = new URLSearchParams(rawQuery);
  if (am.length > 0) params.set("am", am.join(","));
  if (pm.length > 0) params.set("pm", pm.join(","));
  const qs = params.toString();
  return qs ? `${path}?${qs}` : path;
}

export interface BuilderSyncIntent {
  add: { id: string; session: Session } | null;
  frameAmIds: string[];
  framePmIds: string[];
}

function splitIds(raw: string | null): string[] {
  if (!raw) return [];
  const seen = new Set<string>();
  const out: string[] = [];
  for (const part of raw.split(",")) {
    const id = part.trim();
    if (id && !seen.has(id)) {
      seen.add(id);
      out.push(id);
    }
  }
  return out;
}

/** Parse incoming query parameters sent from the AI assistant or product catalog. */
export function parseBuilderSyncParams(params: { get(name: string): string | null }): BuilderSyncIntent {
  const addId = params.get("add")?.trim() || null;
  const rawSession = params.get("session")?.trim();
  const session: Session = rawSession === "pm" ? "pm" : "am";
  return {
    add: addId ? { id: addId, session } : null,
    frameAmIds: splitIds(params.get("am")),
    framePmIds: splitIds(params.get("pm")),
  };
}
