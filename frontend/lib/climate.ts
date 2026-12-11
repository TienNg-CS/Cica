// How a product's texture suits the person's climate. Mirrors TEXTURE_FIT_WEATHER in
// backend/app/scoring/scorer.py, which is what the score uses; this only labels the product list.
import type { AiWeather } from "./types";

const RINSE_OFF = new Set(["cleanser", "makeup_remover"]);

const FIT: Record<AiWeather, Record<string, number>> = {
  hot_humid: { gel: 1, cream: -1, balm: -1, oil: -1 },
  cold_dry: { cream: 1, balm: 1 },
  ac_office: {},
};

/** 1 = suits the climate, -1 = may feel heavy or thin, 0 = neutral or rinsed off. */
export function textureFit(weather: AiWeather, texture: string | null, category: string): -1 | 0 | 1 {
  if (!texture || RINSE_OFF.has(category)) return 0;
  const v = FIT[weather]?.[texture] ?? 0;
  return v > 0 ? 1 : v < 0 ? -1 : 0;
}
