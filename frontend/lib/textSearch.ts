// Accent-insensitive text search on the client, as the catalog search does on the server.

import type { Product } from "./types.ts";

/** Lower case, accents removed, "đ" read as "d": "Thử Nghiệm" and "thu nghiem" fold the same. */
export const fold = (s: string) =>
  s
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .replace(/đ/gi, "d")
    .toLowerCase();

/** True when every word of `query` appears somewhere in `text` (an empty query matches everything). */
export function matchesQuery(text: string, query: string): boolean {
  const haystack = fold(text);
  return fold(query)
    .split(/\s+/)
    .filter(Boolean)
    .every((word) => haystack.includes(word));
}

/**
 * The person's own products matching a search box (on "brand name") and, when given and not empty,
 * a list of categories and of brands.
 */
export function filterOwn(items: Product[], { q, categories = [], brands = [] }: { q: string; categories?: string[]; brands?: string[] }): Product[] {
  return items.filter(
    (p) =>
      (categories.length === 0 || categories.includes(p.category)) &&
      (brands.length === 0 || brands.includes(p.brand)) &&
      matchesQuery(`${p.brand} ${p.name}`, q),
  );
}
