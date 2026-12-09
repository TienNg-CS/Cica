import assert from "node:assert/strict";
import { test } from "node:test";

import { isUserProductId, pruneUserIds } from "./routineIds.ts";

const known = new Set(["u-a"]);

test("drops customer product ids that no longer exist", () => {
  const routine = { am: ["cerave-x", "u-a", "u-gone"], pm: ["u-gone"], pm_days: { "u-gone": [0, 2], "u-a": [1] } };
  assert.deepEqual(pruneUserIds(routine, known), { am: ["cerave-x", "u-a"], pm: [], pm_days: { "u-a": [1] } });
});

test("returns the same routine object when nothing is dropped", () => {
  const routine = { am: ["cerave-x", "u-a"], pm: ["unknown-catalog-id"], pm_days: { "u-a": [1] } };
  assert.equal(pruneUserIds(routine, known), routine);
});

test("keeps pm_days absent when it was absent", () => {
  const result = pruneUserIds({ am: ["u-gone"], pm: [] }, known);
  assert.deepEqual(result, { am: [], pm: [] });
  assert.equal("pm_days" in result, false);
});

test("recognises customer product ids", () => {
  assert.equal(isUserProductId("u-abc"), true);
  assert.equal(isUserProductId("uriage-x"), false);
});
