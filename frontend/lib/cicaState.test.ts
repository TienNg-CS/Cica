import assert from "node:assert/strict";
import { test } from "node:test";

import {
  CICA_BLINK_CLIP,
  cicaStatusCopy,
  computeNextBlinkDelayMs,
  deriveCicaMood,
  isClickNotDrag,
  selectBodyClip,
} from "./cicaState.ts";

test("deriveCicaMood maps conversation states with thinking and alert precedence", () => {
  assert.equal(deriveCicaMood({ thinking: false, messageCount: 1, lastAssistantHardStop: false, justReplied: false }), "greeting");
  assert.equal(deriveCicaMood({ thinking: true, messageCount: 2, lastAssistantHardStop: true, justReplied: true }), "thinking");
  assert.equal(deriveCicaMood({ thinking: false, messageCount: 3, lastAssistantHardStop: true, justReplied: true }), "alert");
  assert.equal(deriveCicaMood({ thinking: false, messageCount: 3, lastAssistantHardStop: false, justReplied: true }), "replied");
  assert.equal(deriveCicaMood({ thinking: false, messageCount: 3, lastAssistantHardStop: false, justReplied: false }), "idle");
});

test("selectBodyClip chooses expected clips and respects reducedMotion and alert", () => {
  assert.deepEqual(selectBodyClip("greeting", false), { clip: "Wave_One_Hand", loop: "once" });
  assert.deepEqual(selectBodyClip("thinking", false), { clip: "Running", loop: "repeat" });
  assert.deepEqual(selectBodyClip("replied", false), { clip: "Wave_One_Hand", loop: "once" });
  assert.deepEqual(selectBodyClip("idle", false), { clip: null, loop: "once" });
  assert.deepEqual(selectBodyClip("alert", false), { clip: null, loop: "once" });

  for (const mood of ["greeting", "idle", "thinking", "replied", "alert"] as const) {
    assert.deepEqual(selectBodyClip(mood, true), { clip: null, loop: "once" });
  }
});

test("isClickNotDrag distinguishes click from orbit drag", () => {
  assert.equal(isClickNotDrag({ x: 100, y: 100 }, { x: 103, y: 104 }), true);
  assert.equal(isClickNotDrag({ x: 100, y: 100 }, { x: 112, y: 100 }), false);
  assert.equal(isClickNotDrag({ x: 10, y: 10 }, { x: 10, y: 20 }, 6), false);
});

test("computeNextBlinkDelayMs clamps delay within 3500..5500ms and exposes blink clip name", () => {
  assert.equal(CICA_BLINK_CLIP, "Cica | Blink");
  assert.equal(computeNextBlinkDelayMs(0), 3500);
  assert.equal(computeNextBlinkDelayMs(1), 5500);
  assert.equal(computeNextBlinkDelayMs(0.5), 4500);
  assert.equal(computeNextBlinkDelayMs(-0.5), 3500);
  assert.equal(computeNextBlinkDelayMs(2), 5500);
});

test("cicaStatusCopy provides non-empty Vietnamese and English copy for all moods", () => {
  for (const mood of ["greeting", "idle", "thinking", "replied", "alert"] as const) {
    const copy = cicaStatusCopy(mood);
    assert.ok(copy.vi.length > 0);
    assert.ok(copy.en.length > 0);
  }
});
