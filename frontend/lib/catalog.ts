// Catalog filter state, kept in the page URL so filtered views can be shared and survive Back.

import type { Text } from "./i18n";
import type { CatalogSort, FreeFrom } from "./types";

export interface CatalogFilters {
  q: string;
  category: string[];
  brand: string[];
  skin_type: string | null;
  concern: string[];
  active: string[];
  exclude: FreeFrom[];
  min_price: number | null;
  max_price: number | null;
  sort: CatalogSort;
  /** Allergy list from the skin profile: allergen groups, active classes, typed ingredient names. */
  allergen: string[];
  avoid_active: string[];
  avoid_ingredient: string[];
}

export const EMPTY_FILTERS: CatalogFilters = {
  q: "",
  category: [],
  brand: [],
  skin_type: null,
  concern: [],
  active: [],
  exclude: [],
  min_price: null,
  max_price: null,
  sort: "name",
  allergen: [],
  avoid_active: [],
  avoid_ingredient: [],
};

export const FREE_FROM: { value: FreeFrom; label: Text }[] = [
  { value: "fragrance", label: { vi: "Hương liệu", en: "Fragrance" } },
  { value: "drying_alcohol", label: { vi: "Cồn khô", en: "Drying alcohol" } },
  { value: "essential_oil", label: { vi: "Tinh dầu", en: "Essential oils" } },
  { value: "comedogenic", label: { vi: "Chất dễ bít tắc", en: "Pore-clogging ingredients" } },
  { value: "harsh_surfactant", label: { vi: "SLS (tẩy rửa mạnh)", en: "SLS (harsh cleanser)" } },
];

export const PRICE_RANGES: { label: Text; min: number | null; max: number | null }[] = [
  { label: { vi: "Dưới 200.000đ", en: "Under 200,000 ₫" }, min: null, max: 200000 },
  { label: { vi: "200.000 – 400.000đ", en: "200,000 – 400,000 ₫" }, min: 200000, max: 400000 },
  { label: { vi: "400.000 – 700.000đ", en: "400,000 – 700,000 ₫" }, min: 400000, max: 700000 },
  { label: { vi: "Trên 700.000đ", en: "Over 700,000 ₫" }, min: 700000, max: null },
];

const SORTS: CatalogSort[] = ["name", "price_asc", "price_desc"];
const FLAGS = FREE_FROM.map((f) => f.value);

function num(value: string | null): number | null {
  if (value === null || value === "") return null;
  const n = Number(value);
  return Number.isFinite(n) && n >= 0 ? n : null;
}

export function filtersFromParams(params: URLSearchParams): CatalogFilters {
  const sort = params.get("sort") as CatalogSort | null;
  return {
    q: params.get("q") ?? "",
    category: params.getAll("category"),
    brand: params.getAll("brand"),
    skin_type: params.get("skin_type"),
    concern: params.getAll("concern"),
    active: params.getAll("active"),
    exclude: params.getAll("exclude").filter((f): f is FreeFrom => FLAGS.includes(f as FreeFrom)),
    min_price: num(params.get("min_price")),
    max_price: num(params.get("max_price")),
    sort: sort && SORTS.includes(sort) ? sort : "name",
    allergen: params.getAll("allergen"),
    avoid_active: params.getAll("avoid_active"),
    avoid_ingredient: params.getAll("avoid_ingredient"),
  };
}

export function filtersToParams(f: CatalogFilters): URLSearchParams {
  const p = new URLSearchParams();
  if (f.q.trim()) p.set("q", f.q.trim());
  f.category.forEach((v) => p.append("category", v));
  f.brand.forEach((v) => p.append("brand", v));
  if (f.skin_type) p.set("skin_type", f.skin_type);
  f.concern.forEach((v) => p.append("concern", v));
  f.active.forEach((v) => p.append("active", v));
  f.exclude.forEach((v) => p.append("exclude", v));
  if (f.min_price !== null) p.set("min_price", String(f.min_price));
  if (f.max_price !== null) p.set("max_price", String(f.max_price));
  if (f.sort !== "name") p.set("sort", f.sort);
  f.allergen.forEach((v) => p.append("allergen", v));
  f.avoid_active.forEach((v) => p.append("avoid_active", v));
  f.avoid_ingredient.forEach((v) => p.append("avoid_ingredient", v));
  return p;
}

/** Number of filters in use (search text and sort are not counted). */
export function activeCount(f: CatalogFilters): number {
  return (
    f.category.length + f.brand.length + (f.skin_type ? 1 : 0) + f.concern.length + f.active.length +
    f.exclude.length + (f.min_price !== null || f.max_price !== null ? 1 : 0) +
    f.allergen.length + f.avoid_active.length + f.avoid_ingredient.length
  );
}

export function toggle<T>(list: T[], value: T): T[] {
  return list.includes(value) ? list.filter((x) => x !== value) : [...list, value];
}
