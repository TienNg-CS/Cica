import assert from "node:assert/strict";
import { test } from "node:test";

import { builderAddUrl, builderFrameUrl, collectFrameProductIds, parseBuilderSyncParams } from "./builderSync.ts";
import type { AiRoutineCardData } from "./types.ts";

function makeCard(amIds: (string | undefined)[], pm1Ids: (string | undefined)[], pm2Ids: (string | undefined)[] = []): AiRoutineCardData {
  const step = (lt: string, id?: string) => ({
    stage: 1,
    lt,
    active_id: null,
    label: lt,
    notes: [],
    suggested_products: id
      ? [
          {
            id,
            name: id,
            brand: "Brand",
            category: "serum",
            category_label: "Serum",
            texture: null,
            price_vnd: 100000,
            size: null,
            image_url: null,
            shopee_url: null,
            source_url: null,
            active_classes: [],
            flags: [],
            flag_labels: [],
            allergen_warnings: [],
            fit_score: 90,
            fit_reasons: [],
            inci_count: 10,
            step_lt: lt,
          },
        ]
      : [],
  });
  return {
    eff_goal_name: "Test",
    eff_goal_idx: 0,
    archetype: 0,
    max_ring: 1,
    sandwich_mode: false,
    fa_lock: false,
    skip_sunscreen_mode: false,
    rec_nights: ["PM3", "PM4"],
    solve_ms: 10,
    sessions: {
      AM: amIds.map((id, i) => step(`LT0${i + 1}`, id)),
      PM1: pm1Ids.map((id, i) => step(`LT1${i + 1}`, id)),
      PM2: pm2Ids.map((id, i) => step(`LT1${i + 1}`, id)),
    },
    synergies: [],
    kept_existing: [],
    dropped_existing: [],
  };
}

test("builderAddUrl encodes product id and session", () => {
  assert.equal(builderAddUrl("cerave-foaming-cleanser", "am"), "/builder?add=cerave-foaming-cleanser&session=am");
  assert.equal(builderAddUrl("u-my item", "pm"), "/builder?add=u-my+item&session=pm");
});

test("collectFrameProductIds deduplicates AM and PM top-1 picks", () => {
  const card = makeCard(["cleanser-1", "sunscreen-1", undefined], ["cleanser-1", "bha-1"], ["cleanser-1", "retinol-1"]);
  assert.deepEqual(collectFrameProductIds(card), {
    am: ["cleanser-1", "sunscreen-1"],
    pm: ["cleanser-1", "bha-1", "retinol-1"],
  });
});

test("builderFrameUrl appends am/pm ids onto frame path", () => {
  const card = makeCard(["c-1", "s-1"], ["c-1", "m-1"]);
  assert.equal(builderFrameUrl("/builder?frame=abc123", card), "/builder?frame=abc123&am=c-1%2Cs-1&pm=c-1%2Cm-1");
});

test("builderFrameUrl leaves path untouched when card has no suggested products", () => {
  const card = makeCard([undefined], [undefined]);
  assert.equal(builderFrameUrl("/builder?frame=abc123", card), "/builder?frame=abc123");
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
