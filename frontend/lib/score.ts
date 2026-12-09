// Score levels and their colours. Status colours are only used for scores and warnings.

import type { Text } from "./i18n";

export type Level = "good" | "ok" | "warn" | "bad";

export function level(score: number): Level {
  if (score >= 85) return "good";
  if (score >= 70) return "ok";
  if (score >= 50) return "warn";
  return "bad";
}

/** CSS colour for SVG strokes and inline styles. */
export const LEVEL_VAR: Record<Level, string> = {
  good: "var(--good)",
  ok: "var(--ok)",
  warn: "var(--warning)",
  bad: "var(--danger)",
};

export const LEVEL_TEXT: Record<Level, string> = {
  good: "text-good",
  ok: "text-ok",
  warn: "text-warning",
  bad: "text-danger",
};

export const LEVEL_BAR: Record<Level, string> = {
  good: "bg-good",
  ok: "bg-ok",
  warn: "bg-warning",
  bad: "bg-danger",
};

export const LEVEL_BADGE: Record<Level, string> = {
  good: "bg-good-soft text-good",
  ok: "bg-good-soft text-ok",
  warn: "bg-warning-soft text-warning",
  bad: "bg-danger-soft text-danger",
};

export const FLAG_LABELS: Record<string, Text> = {
  fragrance: { vi: "Hương liệu", en: "Fragrance" },
  drying_alcohol: { vi: "Cồn khô", en: "Drying alcohol" },
  essential_oil: { vi: "Tinh dầu", en: "Essential oils" },
  comedogenic: { vi: "Dễ bít tắc", en: "Pore-clogging" },
  harsh_surfactant: { vi: "SLS", en: "SLS" },
};
