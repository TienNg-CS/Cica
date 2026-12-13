import assert from "node:assert/strict";
import { test } from "node:test";

import {
  cicaStatusCopy,
  clampFloatPosition,
  computeFloatWaypoints,
  computeNextBlinkDelayMs,
  deriveCicaMood,
  isCicaHeadBoneName,
  isClickNotDrag,
  selectCicaClip,
  selectPokeReaction,
  shouldReduceCicaMotion,
} from "./cicaState.ts";

test("deriveCicaMood maps conversation states with thinking and alert precedence", () => {
  assert.equal(deriveCicaMood({ thinking: false, messageCount: 1, lastAssistantHardStop: false, justReplied: false }), "greeting");
  assert.equal(deriveCicaMood({ thinking: true, messageCount: 2, lastAssistantHardStop: true, justReplied: true }), "thinking");
  assert.equal(deriveCicaMood({ thinking: false, messageCount: 3, lastAssistantHardStop: true, justReplied: true }), "alert");
  assert.equal(deriveCicaMood({ thinking: false, messageCount: 3, lastAssistantHardStop: false, justReplied: true }), "replied");
  assert.equal(deriveCicaMood({ thinking: false, messageCount: 3, lastAssistantHardStop: false, justReplied: false }), "idle");
});

test("selectCicaClip maps moods, typing, and reducedMotion to Cica v5 native clips", () => {
  assert.deepEqual(selectCicaClip({ mood: "greeting", isTyping: false, reducedMotion: false }), {
    clip: "Cica Wave",
    loop: "once",
    paused: false,
  });
  assert.deepEqual(selectCicaClip({ mood: "idle", isTyping: false, reducedMotion: false }), {
    clip: "Cica Idle",
    loop: "repeat",
    paused: false,
  });
  assert.deepEqual(selectCicaClip({ mood: "idle", isTyping: true, reducedMotion: false }), {
    clip: "Cica Listen",
    loop: "repeat",
    paused: false,
  });
  assert.deepEqual(selectCicaClip({ mood: "thinking", isTyping: false, reducedMotion: false }), {
    clip: "Cica Thinking",
    loop: "repeat",
    paused: false,
  });
  assert.deepEqual(selectCicaClip({ mood: "replied", isTyping: false, reducedMotion: false }), {
    clip: "Cica Explain",
    loop: "once",
    paused: false,
  });
  assert.deepEqual(selectCicaClip({ mood: "alert", isTyping: false, reducedMotion: false }), {
    clip: "Cica Listen",
    loop: "repeat",
    paused: false,
  });
  assert.deepEqual(selectCicaClip({ mood: "thinking", isTyping: false, reducedMotion: true }), {
    clip: "Cica Idle",
    loop: "repeat",
    paused: true,
  });
});

test("selectPokeReaction cycles cleanly across Wave, Happy, Shy, and Nod", () => {
  assert.equal(selectPokeReaction(0).clip, "Cica Wave");
  assert.equal(selectPokeReaction(1).clip, "Cica Happy");
  assert.equal(selectPokeReaction(2).clip, "Cica Shy");
  assert.equal(selectPokeReaction(3).clip, "Cica Nod");
  assert.equal(selectPokeReaction(4).clip, "Cica Wave");
});

test("isClickNotDrag distinguishes click from drag", () => {
  assert.equal(isClickNotDrag({ x: 100, y: 100 }, { x: 103, y: 104 }), true);
  assert.equal(isClickNotDrag({ x: 100, y: 100 }, { x: 112, y: 100 }), false);
});

test("computeNextBlinkDelayMs clamps delay within 3500..5500ms", () => {
  assert.equal(computeNextBlinkDelayMs(0), 3500);
  assert.equal(computeNextBlinkDelayMs(1), 5500);
  assert.equal(computeNextBlinkDelayMs(-1), 3500);
  assert.equal(computeNextBlinkDelayMs(2), 5500);
});

test("cicaStatusCopy provides bilingual copy for all moods and typing state", () => {
  for (const mood of ["greeting", "idle", "thinking", "replied", "alert"] as const) {
    const copy = cicaStatusCopy(mood);
    assert.ok(copy.vi.length > 0);
    assert.ok(copy.en.length > 0);
  }
  const typing = cicaStatusCopy("idle", true);
  assert.ok(typing.vi.includes("lắng nghe"));
  assert.ok(typing.en.includes("listening"));
});

test("isCicaHeadBoneName matches both v5 Head and legacy Mixamo head bone names", () => {
  assert.equal(isCicaHeadBoneName("Head"), true);
  assert.equal(isCicaHeadBoneName("mixamorigHead"), true);
  assert.equal(isCicaHeadBoneName("mixamorig:Head"), true);
  assert.equal(isCicaHeadBoneName("Neck"), false);
});

test("shouldReduceCicaMotion honors explicit in-app prefs.motion without freezing on OS battery-saver flags", () => {
  assert.equal(shouldReduceCicaMotion(false, "system"), false);
  assert.equal(shouldReduceCicaMotion(true, "system"), false);
  assert.equal(shouldReduceCicaMotion(false, "reduce"), true);
  assert.equal(shouldReduceCicaMotion(true, "reduce"), true);
});

test("computeFloatWaypoints keeps every waypoint inside viewport bounds", () => {
  const desktop = computeFloatWaypoints({ width: 1440, height: 900 }, { width: 176, height: 216 });
  assert.equal(desktop.length, 4);
  for (const p of desktop) {
    assert.ok(p.x >= 18 && p.x <= 1440 - 176 - 18);
    assert.ok(p.y >= 18 && p.y <= 900 - 216 - 18);
  }

  const mobile = computeFloatWaypoints({ width: 390, height: 844 }, { width: 128, height: 156 });
  assert.equal(mobile.length, 3);
  assert.deepEqual(clampFloatPosition({ x: -50, y: 2000 }, { width: 390, height: 844 }, { width: 128, height: 156 }, 12), {
    x: 12,
    y: 844 - 156 - 12,
  });
});
