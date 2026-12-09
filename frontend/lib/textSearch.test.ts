import assert from "node:assert/strict";
import { test } from "node:test";

import { filterOwn, matchesQuery } from "./textSearch.ts";
import type { Product } from "./types.ts";

test("matchesQuery: every word, any order, accents and case ignored", () => {
  assert.equal(matchesQuery("La Roche-Posay Effaclar Duo", "duo roche"), true);
  assert.equal(matchesQuery("Serum thử nghiệm", "THU nghiem"), true);
  assert.equal(matchesQuery("Đậu đỏ", "dau do"), true);
  assert.equal(matchesQuery("Serum thử nghiệm", "  "), true);
  assert.equal(matchesQuery("Serum thử nghiệm", "serum kem"), false);
});

const own = (id: string, brand: string, name: string, category: Product["category"]) =>
  ({ id, brand, name, category, custom: true }) as Product;
const items = [own("u-1", "Test Lab", "Serum thử", "serum"), own("u-2", "Test Lab", "Kem dưỡng", "moisturizer"), own("u-3", "Other", "Serum B", "serum")];

test("filterOwn: by words in brand and name", () => {
  assert.deepEqual(filterOwn(items, { q: "test serum" }).map((p) => p.id), ["u-1"]);
  assert.deepEqual(filterOwn(items, { q: "" }).map((p) => p.id), ["u-1", "u-2", "u-3"]);
});

test("filterOwn: by categories and brands when given", () => {
  assert.deepEqual(filterOwn(items, { q: "", categories: ["serum"] }).map((p) => p.id), ["u-1", "u-3"]);
  assert.deepEqual(filterOwn(items, { q: "", categories: ["serum"], brands: ["Other"] }).map((p) => p.id), ["u-3"]);
  assert.deepEqual(filterOwn(items, { q: "", categories: [], brands: [] }).map((p) => p.id), ["u-1", "u-2", "u-3"]);
});
