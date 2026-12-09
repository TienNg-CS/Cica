import assert from "node:assert/strict";
import { test } from "node:test";

import { joinIngredients, splitIngredients } from "./ingredientsText.ts";

test("splits a pasted comma list", () => {
  assert.deepEqual(splitIngredients("Aqua, Glycerin, Niacinamide"), ["Aqua", "Glycerin", "Niacinamide"]);
});

test("keeps a comma between digits inside one name", () => {
  assert.deepEqual(splitIngredients("Water, 1,2-Hexanediol, Glycerin"), ["Water", "1,2-Hexanediol", "Glycerin"]);
  assert.deepEqual(splitIngredients("Vitamin B3, 1,2-Hexanediol"), ["Vitamin B3", "1,2-Hexanediol"]);
});

test("keeps commas inside parentheses", () => {
  assert.deepEqual(splitIngredients("Water (Aqua, Eau), Glycerin"), ["Water (Aqua, Eau)", "Glycerin"]);
  assert.deepEqual(splitIngredients("Parfum [Fragrance, Aroma], Aqua"), ["Parfum [Fragrance, Aroma]", "Aqua"]);
});

test("splits on semicolons and new lines, drops the label and the final full stop", () => {
  assert.deepEqual(splitIngredients("Ingredients: Aqua; Glycerin\nParfum."), ["Aqua", "Glycerin", "Parfum"]);
});

test("ignores empty pieces", () => {
  assert.deepEqual(splitIngredients(" , ,\n"), []);
});

test("join then split gives the same list", () => {
  const list = ["1,2-Hexanediol", "Water (Aqua, Eau)"];
  assert.deepEqual(splitIngredients(joinIngredients(list)), list);
});
