import type { Session } from "./types";

/** Build a Routine Builder URL that adds one catalog/user product directly into AM or PM. */
export function builderAddUrl(productId: string, session: Session): string {
  const params = new URLSearchParams({ add: productId, session });
  return `/builder?${params.toString()}`;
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
