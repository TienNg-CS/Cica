import assert from "node:assert/strict";
import { test } from "node:test";

import { builderAddUrl, parseBuilderSyncParams } from "./builderSync.ts";

test("builderAddUrl encodes product id and session", () => {
  assert.equal(builderAddUrl("cerave-foaming-cleanser", "am"), "/builder?add=cerave-foaming-cleanser&session=am");
  assert.equal(builderAddUrl("u-my item", "pm"), "/builder?add=u-my+item&session=pm");
});

test("parseBuilderSyncParams parses add, session and frame ids", () => {
  const p1 = new URLSearchParams("add=cerave-1&session=pm");
  assert.deepEqual(parseBuilderSyncParams(p1), {
    add: { id: "cerave-1", session: "pm" },
    frameAmIds: [],
    framePmIds: [],
  });

  const p2 = new URLSearchParams("frame=f1&am=a1,a2,a1&pm=p1");
  assert.deepEqual(parseBuilderSyncParams(p2), {
    add: null,
    frameAmIds: ["a1", "a2"],
    framePmIds: ["p1"],
  });
});
