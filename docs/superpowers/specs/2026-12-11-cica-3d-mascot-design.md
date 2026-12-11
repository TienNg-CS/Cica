# Cica 3D Mascot Integration on `/ai` — Short Design

**Date:** 2026-12-11  
**Branch:** `feature/skincare-routine-app`  
**Size:** Small change  

## Intent & Why
Bring the user's custom 3D mascot (`Cica-Blink-v2.glb`) into the AI Skincare Advisor (`/ai`) so the assistant feels alive, friendly, and visually tied to the app's aloe/cica aesthetic rather than showing only a static sparkle icon.

## Goals, Non-Goals, Anti-Goals
- **Goals:**
  - Display Cica in a clean, interactive 3D stage at the top of the `/ai` left sidebar (desktop) and via a collapsible preview in `/ai` on mobile.
  - Drive Cica's 4 built-in animations (`Wave_One_Hand`, `Walking`, `Running`, `Cica | Blink`) from real AI chat states (`greeting`, `idle`, `thinking`, `replied`, `alert`).
  - Let users click Cica to trigger a wave and drag to rotate/inspect Cica smoothly.
  - Match the app's Light & Dark themes (`[data-theme="dark"]`) and bilingual UI (`vi` / `en`).
- **Non-goals:**
  - Floating 3D widget on other pages (`/`, `/builder`, `/products`).
  - Lip-sync, voice TTS, or authoring new custom 3D animations outside what `Cica-Blink-v2.glb` + lightweight procedural idle/head-tracking provide.
- **Anti-goals:**
  - Slowing down non-`/ai` routes by loading WebGL or the 4.58 MB `.glb` globally.
  - Cramping chat messages, product cards (`AiProductCards`), or the 4-night routine table (`AiRoutineCard`).
  - Crashing or breaking `/ai` when WebGL is unavailable, during Next.js SSR, or on reduced-motion devices.

## Constraints
- **Frontend stack:** Next.js `15.5.29`, React `19.2.9`, Tailwind CSS v4, TypeScript.
- **Asset:** `Cica-Blink-v2.glb` (4.58 MB, glTF 2.0 with `EXT_texture_webp`, normalized height `0..1`, Mixamo humanoid rig + `Blink` morph target, clips: `Wave_One_Hand` 4.10s, `Walking` 1.03s, `Running` 0.63s, `Cica | Blink` 1.35s).
- **Typography & Theme:** Minimum text size `13px` (`text-xs` = `0.8125rem`); supports Light and Dark modes (`data-theme`).

## Approaches Considered
1. **Option 1 — Left Sidebar Mascot Card on `/ai` (Selected):**
   - Place a compact 3D stage card (~240px tall) at the top of the existing `17rem` left sidebar in `AiClient.tsx`, plus a compact collapsible Cica banner on mobile.
   - *Trade-offs:* Preserves full chat width for product/routine cards and lazy-loads WebGL + `.glb` only on `/ai`; mascot is only visible on `/ai`.
2. **Option 2 — Dedicated 3rd Right Column on `/ai`:**
   - Full-height 3D showcase column on the right side of desktop screens.
   - *Trade-offs:* Bigger visual presence for demos, but narrows the central chat pane on 1280–1366px laptops where `AiProductCards` and `AiRoutineCard` need horizontal room.
3. **Option 3 — Option 1 + Global Floating Widget across all pages:**
   - Adds a corner mini-3D Cica launcher on `/`, `/builder`, and `/products`.
   - *Trade-offs:* Brand presence everywhere, but loads WebGL + 4.58 MB asset on multiple routes and risks obscuring mobile controls.

**Why Option 1 was chosen:** User selected Option 1 for its balance of clean integration, roomy chat/routine layout, and zero impact on other pages.

## Decided Design Details
- **Placement (Desktop & Mobile):**
  - **Desktop (`md+`):** New `CicaMascotCard` sits at the top of `<aside>` in `frontend/components/AiClient.tsx`, above the "New conversation" button and CP-SAT Quick Settings card. Includes a subtle hide/collapse toggle so users can reclaim sidebar space anytime.
  - **Mobile (`<md`):** Compact toggleable Cica strip at the top of the chat card (collapsed or compact preview with tap-to-expand) so mobile users also see and interact with Cica without losing chat space.
- **State-to-Animation Mapping (Builder proposal — confirmable):**
  - **Initial load / New conversation:** Plays `Wave_One_Hand` once (greeting), then settles into a calm breathing idle pose (relaxed arms/gentle sway) while periodically triggering `Cica | Blink`.
  - **AI Thinking (`thinking === true`):** Cross-fades smoothly into `Running` (or `Walking` on quick/light queries — default `Running` to look lively while searching 989 SKUs / solving CP-SAT) with a live status pill underneath (e.g., *"Cica đang tra cứu & giải routine..."*).
  - **AI Reply arrived:** Cross-fades into `Wave_One_Hand` once (celebratory/helpful gesture) when a normal reply or routine card arrives, then returns to calm idle. On `hardStop` (medical referral), stays calm and attentive without cheerful waving.
  - **User interaction:** Clicking Cica triggers `Wave_One_Hand`; dragging rotates Cica smoothly horizontally with gentle auto-return or constrained polar angle; subtle `mixamorig:Head` gaze follows cursor inside the card.
  - **Continuous Blink layer:** `Cica | Blink` runs on an independent additive/parallel timer every ~3.5–5.5s on top of all poses.
  - **Reduced motion (`prefers-reduced-motion`):** Disables continuous body loops and cursor tracking; shows Cica in a clean static hero pose (still inspectable on drag).
- **Rendering & Safety (Builder call):**
  - Copy `Cica-Blink-v2.glb` into `frontend/public/models/cica.glb`.
  - Use `three` + `GLTFLoader` + `OrbitControls` directly inside a client-only component loaded via `next/dynamic(..., { ssr: false })` — avoids React 19 peer-dependency friction and keeps bundle minimal.
  - Show a lightweight skeleton/loading indicator while `.glb` downloads, and a clean graceful fallback badge if WebGL fails to initialize.
  - Properly dispose Three.js renderer, geometries, materials, textures, and `ResizeObserver` / animation frame on unmount.

## Left to the Builder
- Exact camera FOV, distance, target height, and 3-point studio lighting balance (warm key + aloe-tinted rim light) tuned for Light & Dark themes.
- Exact cross-fade durations (e.g., `0.3s`), idle breathing amplitude, and click vs. drag pointer threshold so dragging to orbit doesn't accidentally fire a click-wave.
- Unit tests for the pure state-to-animation mapping logic (`lib/cicaState.ts`) plus `npm run typecheck`, `npm test`, and `npm run build` verification.
