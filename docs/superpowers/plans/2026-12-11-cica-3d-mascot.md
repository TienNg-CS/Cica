# Cica 3D Mascot Integration Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Integrate the user's `Cica-Blink-v2.glb` 3D character as an interactive mascot card at the top of the `/ai` left sidebar (desktop) and as a collapsible mobile preview, driven by real AI assistant states.

**Architecture:** Isolate pure mood/animation/interaction logic in `frontend/lib/cicaState.ts` (unit-tested with `node:test`), render the GLB with vanilla `three` (`GLTFLoader` + `OrbitControls`) inside a client-only `CicaCanvas3D.tsx` loaded via `next/dynamic({ ssr: false })`, wrap it in `CicaMascotCard.tsx` for Light/Dark theming, collapse toggle, and WebGL fallback, and wire it into `frontend/components/AiClient.tsx`.

**Tech Stack:** Next.js 15.5.29, React 19.2.9, TypeScript 5.9.3, Tailwind CSS v4, `three`, `@types/three`, Node built-in test runner (`npm test`).

**Spec:** `docs/superpowers/specs/2026-12-11-cica-3d-mascot-design.md`

## Global Constraints
- Frontend runs Next.js `15.5.29`, React `19.2.9`, Tailwind CSS v4, TypeScript `5.9.3`.
- Model asset is `Cica-Blink-v2.glb` copied to `frontend/public/models/cica.glb` (4.58 MB, `EXT_texture_webp`, clips: `Wave_One_Hand` 4.10s, `Walking` 1.03s, `Running` 0.63s, `Cica | Blink` 1.35s, Mixamo rig with `mixamorig:Head`).
- Minimum UI text size is `13px` (`text-xs` = `0.8125rem`); all user-visible labels support both Vietnamese (`vi`) and English (`en`) via `useI18n()`.
- Light and Dark themes follow `<html data-theme="dark">`.
- WebGL and `/models/cica.glb` load only on `/ai` (client-side only, `ssr: false`).

## Review Focus
- **Medical referral (`hardStop`) reply:** Even immediately after a reply arrives, `deriveCicaMood` returns `"alert"` and `selectBodyClip` returns `clip: null` so Cica never waves cheerfully on a medical warning (pinned in Task 1).
- **Reduced motion (`prefers-reduced-motion: reduce`):** `selectBodyClip` returns `clip: null` for all moods and `CicaCanvas3D` disables periodic blink, idle sway, and head tracking (pinned in Task 1 & Task 2).
- **Drag vs. click ambiguity:** Releasing the pointer after dragging more than `6px` orbits the camera without triggering a click-wave (pinned in Task 1 & Task 2).
- **WebGL unavailable or `.glb` fetch failure:** Catch renderer/loader errors without crashing `/ai` and render a clean aloe-styled fallback card (pinned in Task 2).
- **Unmount / collapse mid-load:** Cancelling or collapsing before `/models/cica.glb` finishes loading must not call state updates or leak Three.js renderer/geometries/textures (pinned in Task 2).

---

### Task 1: Asset, Dependency Setup & Pure Mascot State Module

**Files:**
- Copy: `C:\Users\PC\Downloads\Cica-Blink-v2.glb` → `frontend/public/models/cica.glb`
- Modify: `frontend/package.json` (install `three` and devDependency `@types/three`)
- Create: `frontend/lib/cicaState.ts`
- Test: `frontend/lib/cicaState.test.ts`

**Interfaces:**
- Produces in `frontend/lib/cicaState.ts`:
  - `export type CicaMood = "greeting" | "idle" | "thinking" | "replied" | "alert";`
  - `export type CicaBodyClip = "Wave_One_Hand" | "Walking" | "Running";`
  - `export const CICA_BLINK_CLIP = "Cica | Blink" as const;`
  - `export interface CicaMoodInput { thinking: boolean; messageCount: number; lastAssistantHardStop: boolean; justReplied: boolean; }`
  - `export interface CicaBodyAction { clip: CicaBodyClip | null; loop: "once" | "repeat"; }`
  - `export function deriveCicaMood(input: CicaMoodInput): CicaMood`
  - `export function selectBodyClip(mood: CicaMood, reducedMotion: boolean): CicaBodyAction`
  - `export function cicaStatusCopy(mood: CicaMood): { vi: string; en: string }`
  - `export function isClickNotDrag(start: { x: number; y: number }, end: { x: number; y: number }, thresholdPx?: number): boolean`
  - `export function computeNextBlinkDelayMs(random01: number): number`

- [ ] **Step 1: Copy GLB asset and install `three` + `@types/three`**
  - Copy `C:\Users\PC\Downloads\Cica-Blink-v2.glb` to `frontend/public/models/cica.glb`.
  - Run `npm install three` and `npm install -D @types/three` inside `frontend/`.
  - Verify `frontend/public/models/cica.glb` exists (~4.58 MB) and `three` + `@types/three` appear in `frontend/package.json`.

- [ ] **Step 2: Write the failing test in `frontend/lib/cicaState.test.ts`**

```ts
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
```

- [ ] **Step 3: Run test to verify it fails**
  - Run in `frontend/`: `npm test`
  - Expected: FAIL (`ERR_MODULE_NOT_FOUND` for `./cicaState.ts`).

- [ ] **Step 4: Implement `frontend/lib/cicaState.ts`**
  - Export all types, constants, and functions listed in the Interfaces block.
  - Precedence in `deriveCicaMood`: `thinking` → `"thinking"`, else `lastAssistantHardStop` → `"alert"`, else `messageCount <= 1` → `"greeting"`, else `justReplied` → `"replied"`, else `"idle"`.
  - Default `thresholdPx = 6` in `isClickNotDrag` using Euclidean distance (`Math.hypot`).
  - `computeNextBlinkDelayMs` clamps input `random01` to `[0, 1]` and returns `Math.round(3500 + clamped * 2000)`.
  - Concise, natural `vi` / `en` status labels in `cicaStatusCopy`:
    - `greeting`: `"Cica sẵn sàng hỗ trợ bạn!"` / `"Cica is ready to help!"`
    - `idle`: `"Bấm vào Cica để vẫy tay nhé"` / `"Click Cica to say hi"`
    - `thinking`: `"Cica đang tra cứu & giải routine..."` / `"Cica is searching & solving..."`
    - `replied`: `"Cica gửi gợi ý cho bạn rồi nè!"` / `"Cica has your answer ready!"`
    - `alert`: `"Lưu ý an toàn — cần xem kỹ"` / `"Safety notice — please review"`

- [ ] **Step 5: Run tests & typecheck**
  - Run in `frontend/`: `npm test` and `npm run typecheck`
  - Expected: All tests PASS, 0 TypeScript errors.

- [ ] **Step 6: Commit**
  - Stage `frontend/public/models/cica.glb`, `frontend/package.json`, `frontend/package-lock.json`, `frontend/lib/cicaState.ts`, `frontend/lib/cicaState.test.ts`, and `docs/superpowers/specs/2026-12-11-cica-3d-mascot-design.md`.
  - Commit with message `feat(ai): add Cica 3D model asset, three dependency, and mascot state module`.

---

### Task 2: Three.js Client Canvas (`CicaCanvas3D.tsx`) & Responsive Wrapper (`CicaMascotCard.tsx`)

**Files:**
- Create: `frontend/components/CicaCanvas3D.tsx`
- Create: `frontend/components/CicaMascotCard.tsx`

**Interfaces:**
- Consumes from `frontend/lib/cicaState.ts`: `CicaMood`, `CICA_BLINK_CLIP`, `selectBodyClip`, `cicaStatusCopy`, `isClickNotDrag`, `computeNextBlinkDelayMs`.
- Produces in `frontend/components/CicaCanvas3D.tsx`:
  - `export interface CicaCanvas3DProps { mood: CicaMood; waveNonce: number; reducedMotion: boolean; onReady?: () => void; onError?: (reason: string) => void; onUserWave?: () => void; }`
  - `export default function CicaCanvas3D(props: CicaCanvas3DProps): JSX.Element`
- Produces in `frontend/components/CicaMascotCard.tsx`:
  - `export interface CicaMascotCardProps { mood: CicaMood; waveNonce: number; variant: "sidebar" | "compact"; }`
  - `export function CicaMascotCard(props: CicaMascotCardProps): JSX.Element`

- [ ] **Step 1: Implement `frontend/components/CicaCanvas3D.tsx`**
  - `"use client"` component using `three`, `GLTFLoader`, and `OrbitControls`.
  - Initialize `THREE.WebGLRenderer({ alpha: true, antialias: true, powerPreference: "high-performance" })` inside a `try/catch`; on failure invoke `onError("webgl")` cleanly without throwing.
  - Camera: `PerspectiveCamera(32, width / height, 0.1, 20)` positioned around `(0, 0.62, 2.35)` looking at `(0, 0.50, 0)` so Cica (`y: 0..1`) fills the card with clean breathing room.
  - Studio lighting adapted to `<html data-theme>`:
    - Hemisphere light + warm key directional light + soft aloe-tinted rim light (`#5fc2a6` / `#a7f3d0`) + subtle contact shadow disc under Cica's feet (`y = 0.002`).
    - Observe `data-theme` changes on `document.documentElement` with `MutationObserver` to adjust light intensities smoothly between Light and Dark themes.
  - Controls: `OrbitControls` with `enableZoom = false`, `enablePan = false`, `enableDamping = true`, `minPolarAngle = Math.PI * 0.35`, `maxPolarAngle = Math.PI * 0.56`, target `(0, 0.50, 0)`.
  - Load `/models/cica.glb` via `GLTFLoader`; guard with `let cancelled = false` so unmounting mid-load immediately disposes loaded scene resources and skips callbacks.
  - Animation controller:
    - Maintain `AnimationMixer` on loaded `gltf.scene`.
    - Map clips by name (`Wave_One_Hand`, `Running`, `Walking`, `Cica | Blink`).
    - React to `mood`, `waveNonce`, and `reducedMotion` via refs/effects: cross-fade (`0.25s`) to `selectBodyClip(mood, reducedMotion)`. For `loop === "once"` clips (like `Wave_One_Hand`), listen for `mixer` `"finished"` event to fade back to the relaxed standing pose cleanly (`clampWhenFinished = false`).
    - Independent blink loop: schedule `Cica | Blink` (`LoopOnce`, `repetitions = 1`) via `setTimeout` using `computeNextBlinkDelayMs(Math.random())` when `!reducedMotion`.
    - Subtle `mixamorig:Head` gaze tracking when pointer moves inside the canvas (clamped ±0.28 rad yaw, ±0.16 rad pitch, smoothly lerped, disabled when `reducedMotion` or dragging) + gentle idle vertical breathing sway (`0.008` units) when no body clip is active and `!reducedMotion`.
    - Pointer down/up click detection using `isClickNotDrag`: a genuine click plays `Wave_One_Hand` once (unless `reducedMotion`) and calls `onUserWave?.()`.
  - Full teardown in effect cleanup: set `cancelled = true`, clear blink timer, cancel `requestAnimationFrame`, disconnect `ResizeObserver` and `MutationObserver`, remove pointer listeners, dispose `OrbitControls`, traverse scene to dispose geometries/materials/textures, dispose `renderer`, and remove canvas DOM node.

- [ ] **Step 2: Implement `frontend/components/CicaMascotCard.tsx`**
  - Dynamically import `CicaCanvas3D` via `next/dynamic(() => import("@/components/CicaCanvas3D"), { ssr: false })`.
  - Detect `prefers-reduced-motion: reduce` via `window.matchMedia` listener.
  - Support `variant="sidebar"` (desktop left column):
    - Styled `Card` matching `AiClient.tsx` (`p-3`, aloe-tinted soft radial backdrop behind the 3D stage, height `h-56` / ~224px canvas stage).
    - Top bar: "Cica" badge/name + live status indicator dot + collapse/expand button (`ChevronUpIcon`/`ChevronDownIcon`) with accessible `aria-label`.
    - Loading overlay shimmer/spinner until `onReady` fires; clean graceful fallback icon + message if `onError` fires.
    - Bottom status bar (`text-xs`, ≥13px): `pick(cicaStatusCopy(mood))` + subtle interaction hint (`"Kéo xoay • Bấm vẫy tay"` / `"Drag to spin • Click to wave"`).
  - Support `variant="compact"` (mobile `<md`):
    - Compact expandable bar inside the `/ai` chat card (collapsed by default on mobile to keep the chat roomy; shows Cica status + `"Xem Cica 3D"` / `"Show 3D Cica"` button; tapping expands a `h-52` interactive 3D stage).

- [ ] **Step 3: Run typecheck and build**
  - Run in `frontend/`: `npm run typecheck` and `npm run build`
  - Expected: Clean TypeScript compilation and Next.js production build with zero SSR errors from `three`.

- [ ] **Step 4: Commit**
  - Stage `frontend/components/CicaCanvas3D.tsx` and `frontend/components/CicaMascotCard.tsx`.
  - Commit with message `feat(ai): add interactive Three.js Cica 3D mascot card`.

---

### Task 3: Integrate Cica into `AiClient.tsx` & Verify Live Experience

**Files:**
- Modify: `frontend/components/AiClient.tsx`

**Interfaces:**
- Consumes from `frontend/lib/cicaState.ts`: `deriveCicaMood`.
- Consumes from `frontend/components/CicaMascotCard.tsx`: `CicaMascotCard`.

- [ ] **Step 1: Wire mascot state & components in `frontend/components/AiClient.tsx`**
  - Add `justReplied` boolean state (and ref timer cleared on unmount) + `waveNonce` counter state.
  - Whenever a new assistant message is appended (in `send`, `runQuickSolve`, and `handleQuizComplete`), set `justReplied` to `true` and schedule resetting it to `false` after `4200ms` (cleared if user sends another message or starts a new conversation).
  - In "Cuộc trò chuyện mới" button handler, reset `justReplied(false)` and increment `waveNonce` so Cica waves again for the fresh chat.
  - Compute `lastAssistantHardStop` from the most recent assistant message (`messages[messages.length - 1]?.role === "assistant" && Boolean(messages[messages.length - 1]?.hardStop)`).
  - Derive `cicaMood = deriveCicaMood({ thinking, messageCount: messages.length, lastAssistantHardStop, justReplied })`.
  - Render `<CicaMascotCard mood={cicaMood} waveNonce={waveNonce} variant="sidebar" />` at the very top of `<aside>` (above "Cuộc trò chuyện mới").
  - Render `<div className="border-b px-4 py-2 md:hidden"><CicaMascotCard mood={cicaMood} waveNonce={waveNonce} variant="compact" /></div>` just under `<header>` inside the main chat `<Card>` for mobile screens.

- [ ] **Step 2: Run full verification suite**
  - Run in `frontend/`: `npm test`, `npm run typecheck`, `npm run build`.
  - Expected: All unit tests pass, `tsc --noEmit` exits 0, `next build` exits 0.

- [ ] **Step 3: Visual & runtime smoke check**
  - Start the Next.js dev server (or check in browser if user wants / inspect `/ai` route response) and confirm `/models/cica.glb` serves `200 OK` with `model/gltf-binary` or valid bytes and zero console/hydration errors.

- [ ] **Step 4: Commit**
  - Stage `frontend/components/AiClient.tsx` and `docs/superpowers/plans/2026-12-11-cica-3d-mascot.md`.
  - Commit with message `feat(ai): integrate Cica 3D mascot into AI assistant sidebar`.
