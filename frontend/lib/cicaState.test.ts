import assert from "node:assert/strict";
import { test } from "node:test";

import {
  CICA_BLINK_CLIP,
  cicaStatusCopy,
  computeNextBlinkDelayMs,
  deriveCicaMood,
  isCicaHeadBoneName,
  isClickNotDrag,
  selectActiveMascotSlot,
  selectBodyClip,
  selectFacialExpression,
  shouldReduceCicaMotion,
} from "./cicaState.ts";

test("deriveCicaMood maps conversation states with thinking and alert precedence", () => {
  assert.equal(deriveCicaMood({ thinking: false, messageCount: 1, lastAssistantHardStop: false, justReplied: false }), "greeting");
  assert.equal(deriveCicaMood({ thinking: true, messageCount: 2, lastAssistantHardStop: true, justReplied: true }), "thinking");
  assert.equal(deriveCicaMood({ thinking: false, messageCount: 3, lastAssistantHardStop: true, justReplied: true }), "alert");
  assert.equal(deriveCicaMood({ thinking: false, messageCount: 3, lastAssistantHardStop: false, justReplied: true }), "replied");
  assert.equal(deriveCicaMood({ thinking: false, messageCount: 3, lastAssistantHardStop: false, justReplied: false }), "idle");
});

test("selectBodyClip chooses expected clips, clamps once-clips for smooth fadeOut, and respects reducedMotion and alert", () => {
  assert.deepEqual(selectBodyClip("greeting", false), { clip: "Wave_One_Hand", loop: "once", clampWhenFinished: true });
  assert.deepEqual(selectBodyClip("thinking", false), { clip: null, loop: "once", clampWhenFinished: false });
  assert.deepEqual(selectBodyClip("replied", false), { clip: null, loop: "once", clampWhenFinished: false });
  assert.deepEqual(selectBodyClip("idle", false), { clip: null, loop: "once", clampWhenFinished: false });
  assert.deepEqual(selectBodyClip("alert", false), { clip: null, loop: "once", clampWhenFinished: false });

  for (const mood of ["greeting", "idle", "thinking", "replied", "alert"] as const) {
    assert.deepEqual(selectBodyClip(mood, true), { clip: null, loop: "once", clampWhenFinished: false });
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

test("selectActiveMascotSlot mounts at most one viewport slot and skips SSR/pre-hydration", () => {
  assert.equal(selectActiveMascotSlot(null), null);
  assert.equal(selectActiveMascotSlot(true), "sidebar");
  assert.equal(selectActiveMascotSlot(false), "compact");
});

test("isCicaHeadBoneName matches both raw and GLTFLoader-sanitized Mixamo head bone names", () => {
  assert.equal(isCicaHeadBoneName("mixamorigHead"), true);
  assert.equal(isCicaHeadBoneName("mixamorig:Head"), true);
  assert.equal(isCicaHeadBoneName("mixamorigHeadTop_End"), false);
  assert.equal(isCicaHeadBoneName("mixamorig:Neck"), false);
});

test("shouldReduceCicaMotion honors both OS prefers-reduced-motion and in-app prefs.motion", () => {
  assert.equal(shouldReduceCicaMotion(false, "system"), false);
  assert.equal(shouldReduceCicaMotion(true, "system"), true);
  assert.equal(shouldReduceCicaMotion(false, "reduce"), true);
  assert.equal(shouldReduceCicaMotion(true, "reduce"), true);
  assert.equal(shouldReduceCicaMotion(false, undefined), false);
});

test("selectFacialExpression maps moods, typing, and waving to non-conflicting morph weights", () => {
  const idle = selectFacialExpression({ mood: "idle", isTyping: false, isWaving: false });
  assert.equal(idle.MouthClose, 1);
  assert.equal(idle.MouthSmile, 0);
  assert.equal(idle.BrowConcern, 0);

  // Standing still after the initial greeting wave finishes must also close the mouth
  const postGreetingWave = selectFacialExpression({ mood: "greeting", isTyping: false, isWaving: false });
  assert.equal(postGreetingWave.MouthClose, 1);
  assert.equal(postGreetingWave.MouthSmile, 0);

  const typing = selectFacialExpression({ mood: "idle", isTyping: true, isWaving: false });
  assert.ok(typing.EyeWide > 0);
  assert.equal(typing.MouthClose, 1);

  const thinking = selectFacialExpression({ mood: "thinking", isTyping: false, isWaving: false });
  assert.ok(thinking.BrowThink > 0.5);
  assert.ok(thinking.MouthO > 0);

  const replied = selectFacialExpression({ mood: "replied", isTyping: false, isWaving: false });
  assert.ok(replied.EyeSmile > 0.5);
  assert.ok(replied.MouthSmile > 0.5);

  const waving = selectFacialExpression({ mood: "greeting", isTyping: false, isWaving: true });
  assert.ok(waving.EyeSmile > 0.5);
  assert.ok(waving.MouthSmile > 0.5);

  const alert = selectFacialExpression({ mood: "alert", isTyping: false, isWaving: false });
  assert.ok(alert.BrowConcern > 0.5);
  assert.equal(alert.MouthClose, 1);
  assert.equal(alert.EyeSmile, 0);
  assert.equal(alert.MouthSmile, 0);
});
