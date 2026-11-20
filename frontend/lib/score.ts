export function levelClass(score: number): string {
  if (score >= 85) return "lvl-good";
  if (score >= 70) return "lvl-ok";
  if (score >= 50) return "lvl-warn";
  return "lvl-bad";
}

export function levelColor(score: number): string {
  if (score >= 85) return "var(--good)";
  if (score >= 70) return "var(--ok)";
  if (score >= 50) return "var(--warn)";
  return "var(--bad)";
}

export const FLAG_LABELS: Record<string, string> = {
  fragrance: "Hương liệu",
  drying_alcohol: "Cồn khô",
  essential_oil: "Tinh dầu",
  comedogenic: "Dễ bít tắc",
  harsh_surfactant: "SLS",
};
