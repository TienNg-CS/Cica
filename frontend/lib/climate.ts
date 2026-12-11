// How a product's texture suits the person's climate. The table comes from the scorer through
// GET /meta (texture_fit_weather), so the product list marks textures exactly as they are scored.
import type { AiWeather } from "./types";

const RINSE_OFF = new Set(["cleanser", "makeup_remover"]);

/** 1 = suits the climate, -1 = may feel heavy or thin, 0 = neutral, rinsed off or unknown. */
export function textureFit(
  table: Record<string, Record<string, number>> | undefined,
  weather: AiWeather,
  texture: string | null,
  category: string,
): -1 | 0 | 1 {
  if (!table || !texture || RINSE_OFF.has(category)) return 0;
  const v = table[weather]?.[texture] ?? 0;
  return v > 0 ? 1 : v < 0 ? -1 : 0;
}
