"use client";

import { EyeOffIcon, LeafIcon, MoveIcon, PinIcon, RotateCcwIcon, SparklesIcon, WindIcon } from "lucide-react";
import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";

import type { CicaFlightTelemetry } from "@/components/CicaCanvas3D";
import { Button } from "@/components/ui/button";
import {
  cicaStatusCopy,
  clampFloatPosition,
  computeFloatWaypoints,
  isClickNotDrag,
  selectPokeReaction,
  shouldReduceCicaMotion,
  type BilingualText,
  type CicaClipName,
  type CicaMood,
  type PointerPoint,
} from "@/lib/cicaState";
import { useI18n } from "@/lib/i18n";
import { usePrefs } from "@/lib/prefs";
import { cn } from "@/lib/utils";

const CicaCanvas3D = dynamic(() => import("@/components/CicaCanvas3D"), {
  ssr: false,
});

export interface CicaFloatingCompanionProps {
  mood: CicaMood;
  isTyping: boolean;
  isReplying?: boolean;
  celebrationNonce: number;
  visible: boolean;
  onHide: () => void;
}

export function CicaFloatingCompanion({
  mood,
  isTyping,
  isReplying = false,
  celebrationNonce,
  visible,
  onHide,
}: CicaFloatingCompanionProps) {
  const { t, pick } = useI18n();
  const { prefs } = usePrefs();
  const [osReducedMotion, setOsReducedMotion] = useState(false);
  const [roaming, setRoaming] = useState(true);
  const [ready, setReady] = useState(false);
  const [errorReason, setErrorReason] = useState<string | null>(null);
  const [retryKey, setRetryKey] = useState(0);

  const [overrideClip, setOverrideClip] = useState<CicaClipName | null>(null);
  const [overrideNonce, setOverrideNonce] = useState(0);
  const [sparkleBurstNonce, setSparkleBurstNonce] = useState(0);
  const [bubbleText, setBubbleText] = useState<BilingualText | null>(null);
  const [bubbleVisible, setBubbleVisible] = useState(false);
  const [spinYaw, setSpinYaw] = useState(0);
  const [spinPitch, setSpinPitch] = useState(0);
  const [isSpinning, setIsSpinning] = useState(false);
  const [isMoving, setIsMoving] = useState(false);

  const wrapperRef = useRef<HTMLDivElement>(null);
  const pokeCountRef = useRef(0);
  const lastCelebrationRef = useRef(celebrationNonce);
  const bubbleTimerRef = useRef<number | null>(null);

  // Floating spring-physics refs (imperative DOM transform for silky 60fps with zero React re-renders)
  const posRef = useRef<PointerPoint>({ x: 0, y: 0 });
  const velRef = useRef<{ vx: number; vy: number }>({ vx: 0, vy: 0 });
  const targetRef = useRef<PointerPoint>({ x: 0, y: 0 });
  const smoothTargetRef = useRef<PointerPoint>({ x: 0, y: 0 });
  const flightTelemetryRef = useRef<CicaFlightTelemetry>({ vx: 0, vy: 0, bob: 0, facingYaw: -0.22 });
  const initializedRef = useRef(false);
  const waypointIdxRef = useRef(0);
  const movingRef = useRef(false);
  const moveStartPointerRef = useRef<PointerPoint | null>(null);
  const moveStartPosRef = useRef<PointerPoint>({ x: 0, y: 0 });
  const spinningRef = useRef(false);
  const spinStartPointerRef = useRef<PointerPoint | null>(null);
  const spinStartAnglesRef = useRef<{ yaw: number; pitch: number }>({ yaw: 0, pitch: 0 });
  const roamingRef = useRef(roaming);
  const moodRef = useRef(mood);
  const isTypingRef = useRef(isTyping);
  const isReplyingRef = useRef(isReplying);
  roamingRef.current = roaming;
  moodRef.current = mood;
  isTypingRef.current = isTyping;
  isReplyingRef.current = isReplying;

  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setOsReducedMotion(mq.matches);
    const onChange = (e: MediaQueryListEvent) => setOsReducedMotion(e.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  // Pass reducedMotion=false to 3D canvas so Cica's 8 animations, facial expressions & serum pearls
  // always play when visible; users can Park or Hide Cica directly from her hover bar.
  const reducedMotion = false;
  const reducedMotionRef = useRef(reducedMotion);
  reducedMotionRef.current = reducedMotion;

  // Keep prefs reference available for future preferences without freezing Cica into a statue
  void osReducedMotion;
  void prefs.motion;
  void shouldReduceCicaMotion;

  const showBubble = (copy: BilingualText, durationMs = 4600) => {
    setBubbleText(copy);
    setBubbleVisible(true);
    if (bubbleTimerRef.current !== null) {
      window.clearTimeout(bubbleTimerRef.current);
    }
    if (durationMs > 0) {
      bubbleTimerRef.current = window.setTimeout(() => {
        bubbleTimerRef.current = null;
        setBubbleVisible(false);
      }, durationMs);
    }
  };

  useEffect(() => {
    return () => {
      if (bubbleTimerRef.current !== null) {
        window.clearTimeout(bubbleTimerRef.current);
      }
    };
  }, []);

  // Update speech bubble & trigger 3D sparkle burst automatically on meaningful mood changes
  useEffect(() => {
    if (!visible) return;
    if (mood === "thinking") {
      showBubble(cicaStatusCopy("thinking"), 0);
    } else if (mood === "alert") {
      showBubble(cicaStatusCopy("alert"), 6500);
    } else if (mood === "replied") {
      showBubble(cicaStatusCopy("replied"), 4200);
      setSparkleBurstNonce((n) => n + 1);
    } else if (mood === "greeting") {
      showBubble(cicaStatusCopy("greeting"), 4800);
    }
  }, [mood, visible]);

  // Play Cica Happy + sparkle burst when user completes Skin Quiz or starts a fresh celebration
  useEffect(() => {
    if (celebrationNonce === lastCelebrationRef.current) return;
    lastCelebrationRef.current = celebrationNonce;
    setOverrideClip("Cica Happy");
    setOverrideNonce((n) => n + 1);
    setSparkleBurstNonce((n) => n + 1);
    showBubble(
      {
        vi: "Tuyệt vời! Cica đã ghi nhớ hồ sơ làn da của cậu rồi!",
        en: "Awesome! Cica saved your skin profile!",
      },
      4800,
    );
  }, [celebrationNonce]);

  // Compute a cozy perch right next to the latest AI reply bubble without covering its text
  const computeReplyPerch = (vp: { width: number; height: number }, sz: { width: number; height: number }): PointerPoint | null => {
    const replyEl = document.querySelector<HTMLElement>("[data-cica-latest-reply='true']");
    if (!replyEl) return null;
    const rect = replyEl.getBoundingClientRect();
    if (rect.width <= 0 || rect.height <= 0) return null;

    const fitsOnRight = rect.right + 10 + sz.width <= vp.width - 12;
    const desired: PointerPoint = fitsOnRight
      ? {
          x: rect.right + 10,
          y: Math.max(84, Math.min(rect.top - 16, vp.height - sz.height - 120)),
        }
      : {
          x: rect.right - sz.width * 0.85,
          y: Math.max(84, Math.min(rect.top - sz.height * 0.65, vp.height - sz.height - 135)),
        };
    return clampFloatPosition(desired, vp, sz);
  };

  // Glide Cica up to the latest chat reply bubble while streaming and when she finishes replying
  useEffect(() => {
    if (!visible || typeof window === "undefined") return;
    if (!isReplying && mood !== "replied") return;
    if (movingRef.current || spinningRef.current || !roamingRef.current || reducedMotionRef.current) return;

    const glideToReply = () => {
      if (movingRef.current || spinningRef.current || !roamingRef.current || reducedMotionRef.current) return;
      const vp = { width: window.innerWidth, height: window.innerHeight };
      const sz = window.innerWidth < 768 ? { width: 132, height: 164 } : { width: 176, height: 218 };
      const perch = computeReplyPerch(vp, sz);
      if (perch) {
        targetRef.current = perch;
        flightTelemetryRef.current.facingYaw = -0.34;
      }
    };

    // Wait briefly when streaming starts/finishes so chat scroll settles before aiming once
    const delayMs = mood === "replied" ? 220 : 120;
    const settleTimer = window.setTimeout(glideToReply, delayMs);
    return () => window.clearTimeout(settleTimer);
  }, [isReplying, mood, visible]);

  // Immediately glide Cica close to the chat composer when the user starts typing
  useEffect(() => {
    if (!visible || !isTyping || typeof window === "undefined") return;
    if (movingRef.current || spinningRef.current || !roamingRef.current || reducedMotionRef.current) return;

    const vp = { width: window.innerWidth, height: window.innerHeight };
    const sz = window.innerWidth < 768 ? { width: 132, height: 164 } : { width: 176, height: 218 };
    const composer = document.querySelector<HTMLElement>("[data-cica-composer]");
    if (composer) {
      const rect = composer.getBoundingClientRect();
      const desired = {
        x: rect.right - sz.width * 0.42,
        y: rect.top - sz.height * 0.78,
      };
      targetRef.current = clampFloatPosition(desired, vp, sz);
      flightTelemetryRef.current.facingYaw = -0.32;
    } else {
      const waypoints = computeFloatWaypoints(vp, sz);
      targetRef.current = waypoints[0];
    }
  }, [isTyping, visible]);

  // Free-roam floating loop across the /ai viewport
  useEffect(() => {
    if (!visible || typeof window === "undefined") return;

    const getWidgetSize = () => {
      const mobile = window.innerWidth < 768;
      return mobile ? { width: 132, height: 164 } : { width: 176, height: 218 };
    };

    const initPosition = () => {
      const vp = { width: window.innerWidth, height: window.innerHeight };
      const sz = getWidgetSize();
      const waypoints = computeFloatWaypoints(vp, sz);
      if (!initializedRef.current) {
        posRef.current = { ...waypoints[0] };
        targetRef.current = { ...waypoints[0] };
        smoothTargetRef.current = { ...waypoints[0] };
        initializedRef.current = true;
      } else {
        posRef.current = clampFloatPosition(posRef.current, vp, sz);
        targetRef.current = clampFloatPosition(targetRef.current, vp, sz);
        smoothTargetRef.current = clampFloatPosition(smoothTargetRef.current, vp, sz);
      }
    };

    initPosition();

    const pickNextWaypoint = () => {
      if (movingRef.current || spinningRef.current || !roamingRef.current || reducedMotionRef.current) return;
      const vp = { width: window.innerWidth, height: window.innerHeight };
      const sz = getWidgetSize();
      const waypoints = computeFloatWaypoints(vp, sz);

      // While replying / right after replying, stay perched beside the latest AI message bubble
      if (isReplyingRef.current || moodRef.current === "replied") {
        const replyEl = document.querySelector<HTMLElement>("[data-cica-latest-reply='true']");
        if (replyEl) {
          const rect = replyEl.getBoundingClientRect();
          if (rect.width > 0 && rect.height > 0) {
            const fitsOnRight = rect.right + 10 + sz.width <= vp.width - 12;
            const desired = fitsOnRight
              ? {
                  x: rect.right + 10,
                  y: Math.max(84, Math.min(rect.top - 16, vp.height - sz.height - 120)),
                }
              : {
                  x: rect.right - sz.width * 0.85,
                  y: Math.max(84, Math.min(rect.top - sz.height * 0.65, vp.height - sz.height - 135)),
                };
            targetRef.current = clampFloatPosition(desired, vp, sz);
            return;
          }
        }
      }

      // When typing, stay perched cozily next to the chat composer
      if (isTypingRef.current) {
        const composer = document.querySelector<HTMLElement>("[data-cica-composer]");
        if (composer) {
          const rect = composer.getBoundingClientRect();
          targetRef.current = clampFloatPosition(
            { x: rect.right - sz.width * 0.42, y: rect.top - sz.height * 0.78 },
            vp,
            sz,
          );
        } else {
          waypointIdxRef.current = 0;
          targetRef.current = waypoints[0];
        }
        return;
      }

      waypointIdxRef.current = (waypointIdxRef.current + 1) % waypoints.length;
      targetRef.current = waypoints[waypointIdxRef.current];
    };

    let patrolTimer: number | null = null;
    const scheduleNextPatrol = (delayMs?: number) => {
      if (patrolTimer !== null) window.clearTimeout(patrolTimer);
      const wait = delayMs ?? Math.round(5200 + Math.random() * 3200);
      patrolTimer = window.setTimeout(() => {
        pickNextWaypoint();
        scheduleNextPatrol();
      }, wait);
    };

    // Start first gentle glide 1.5s after entering /ai, then drift organically on random intervals
    scheduleNextPatrol(1500);
    const onResize = () => initPosition();
    window.addEventListener("resize", onResize);

    let rafId = 0;
    let lastTs = performance.now();
    let bobPhase = 0;
    let currentBobSpeed = 1.75;
    let currentBankDeg = 0;
    const MAX_SPEED = 360;

    const tick = (now: number) => {
      rafId = window.requestAnimationFrame(tick);
      const dt = Math.min((now - lastTs) / 1000, 0.033);
      lastTs = now;
      const tSec = now / 1000;

      const el = wrapperRef.current;
      if (!el) return;

      // Continuously integrate bob phase so switching mood never causes a sudden vertical phase jump
      const targetBobSpeed = moodRef.current === "thinking" ? 2.45 : 1.7;
      currentBobSpeed += (targetBobSpeed - currentBobSpeed) * Math.min(1, dt * 3.5);
      bobPhase += dt * currentBobSpeed;

      // Continuous organic figure-8 hover drift so Cica always feels weightless & buoyant
      const driftX = movingRef.current ? 0 : Math.sin(tSec * 0.58) * 10;
      const driftY = movingRef.current ? 0 : Math.sin(tSec * 1.16) * 5.5;
      const bobNorm = movingRef.current ? 0 : Math.sin(bobPhase);
      const bobY = bobNorm * 9;

      if (!movingRef.current) {
        // Low-pass filter target changes so mid-flight redirects curve smoothly without snapping
        const targetEase = 1 - Math.exp(-3.4 * dt);
        smoothTargetRef.current.x += (targetRef.current.x - smoothTargetRef.current.x) * targetEase;
        smoothTargetRef.current.y += (targetRef.current.y - smoothTargetRef.current.y) * targetEase;

        // Critically-damped glide: silky takeoff, gentle arc, zero bouncy overshoot
        const isEager = moodRef.current === "thinking" || moodRef.current === "replied" || isTypingRef.current || isReplyingRef.current;
        const stiffness = isEager ? 3.0 : 2.2;
        const damping = isEager ? 3.55 : 3.05;
        const goalX = smoothTargetRef.current.x + driftX;
        const goalY = smoothTargetRef.current.y + driftY;
        const ax = (goalX - posRef.current.x) * stiffness - velRef.current.vx * damping;
        const ay = (goalY - posRef.current.y) * stiffness - velRef.current.vy * damping;
        velRef.current.vx += ax * dt;
        velRef.current.vy += ay * dt;

        // Soft max speed cap so long vertical hops feel graceful like floating in air
        const speed = Math.hypot(velRef.current.vx, velRef.current.vy);
        if (speed > MAX_SPEED) {
          const s = MAX_SPEED / speed;
          velRef.current.vx *= s;
          velRef.current.vy *= s;
        }

        posRef.current.x += velRef.current.vx * dt;
        posRef.current.y += velRef.current.vy * dt;

        // Update facing yaw imperatively (zero React re-renders!)
        if (!isTypingRef.current && !isReplyingRef.current && moodRef.current !== "replied") {
          flightTelemetryRef.current.facingYaw = posRef.current.x < window.innerWidth * 0.45 ? 0.24 : -0.22;
        }
      } else {
        velRef.current.vx = 0;
        velRef.current.vy = 0;
      }

      // Feed live velocity & buoyancy height directly to the 3D scene for 3D banking, halo & skincare orbit
      flightTelemetryRef.current.vx = velRef.current.vx;
      flightTelemetryRef.current.vy = velRef.current.vy;
      flightTelemetryRef.current.bob = -bobNorm; // +1 when visually highest (bobY negative)

      const targetBankDeg = Math.max(-4.5, Math.min(4.5, velRef.current.vx * 0.011));
      currentBankDeg += (targetBankDeg - currentBankDeg) * Math.min(1, dt * 6.5);
      el.style.transform = `translate3d(${posRef.current.x.toFixed(2)}px, ${(posRef.current.y + bobY).toFixed(2)}px, 0) rotate(${currentBankDeg.toFixed(2)}deg)`;
    };

    rafId = window.requestAnimationFrame(tick);

    return () => {
      window.cancelAnimationFrame(rafId);
      if (patrolTimer !== null) window.clearTimeout(patrolTimer);
      window.removeEventListener("resize", onResize);
    };
  }, [visible]);

  if (!visible) return null;

  // Dragging directly on Cica spins her smoothly in full 360-degree 3D; short click pokes her!
  const handleSpinPointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (e.pointerType === "mouse" && e.button !== 0) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    spinningRef.current = true;
    setIsSpinning(true);
    spinStartPointerRef.current = { x: e.clientX, y: e.clientY };
    spinStartAnglesRef.current = { yaw: spinYaw, pitch: spinPitch };
  };

  const handleSpinPointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!spinningRef.current || !spinStartPointerRef.current) return;
    const dx = e.clientX - spinStartPointerRef.current.x;
    const dy = e.clientY - spinStartPointerRef.current.y;
    setSpinYaw(spinStartAnglesRef.current.yaw + dx * 0.014);
    setSpinPitch(Math.max(-0.35, Math.min(0.35, spinStartAnglesRef.current.pitch + dy * 0.008)));
  };

  const handleSpinPointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!spinningRef.current) return;
    const start = spinStartPointerRef.current;
    spinningRef.current = false;
    setIsSpinning(false);
    spinStartPointerRef.current = null;

    if (start && isClickNotDrag(start, { x: e.clientX, y: e.clientY }, 8)) {
      const reaction = selectPokeReaction(pokeCountRef.current);
      pokeCountRef.current += 1;
      setOverrideClip(reaction.clip);
      setOverrideNonce((n) => n + 1);
      showBubble(reaction.line, 4400);
    }
  };

  // Dedicated move handle on the pill lets user drag Cica to any corner of the screen
  const handleMovePointerDown = (e: React.PointerEvent<HTMLButtonElement>) => {
    if (e.pointerType === "mouse" && e.button !== 0) return;
    e.stopPropagation();
    e.currentTarget.setPointerCapture(e.pointerId);
    movingRef.current = true;
    setIsMoving(true);
    moveStartPointerRef.current = { x: e.clientX, y: e.clientY };
    moveStartPosRef.current = { ...posRef.current };
  };

  const handleMovePointerMove = (e: React.PointerEvent<HTMLButtonElement>) => {
    if (!movingRef.current || !moveStartPointerRef.current) return;
    const dx = e.clientX - moveStartPointerRef.current.x;
    const dy = e.clientY - moveStartPointerRef.current.y;
    const mobile = window.innerWidth < 768;
    const sz = mobile ? { width: 132, height: 164 } : { width: 176, height: 218 };
    const next = clampFloatPosition(
      { x: moveStartPosRef.current.x + dx, y: moveStartPosRef.current.y + dy },
      { width: window.innerWidth, height: window.innerHeight },
      sz,
    );
    posRef.current = next;
    targetRef.current = next;
    smoothTargetRef.current = next;
  };

  const handleMovePointerUp = () => {
    if (!movingRef.current) return;
    movingRef.current = false;
    setIsMoving(false);
    moveStartPointerRef.current = null;
    setRoaming(false);
  };

  const handleRetry = () => {
    setErrorReason(null);
    setReady(false);
    setRetryKey((k) => k + 1);
  };

  const bubbleOnLeft = typeof window !== "undefined" && posRef.current.x > window.innerWidth * 0.5;

  return (
    <div className="pointer-events-none fixed inset-0 z-30 overflow-hidden" aria-live="polite">
      <div
        ref={wrapperRef}
        className="group pointer-events-none fixed top-0 left-0 flex flex-col items-center will-change-transform"
        style={{ width: "clamp(132px, 14vw, 176px)" }}
      >
        {/* Floating glassmorphism speech bubble */}
        {bubbleVisible && bubbleText && (
          <div
            className={cn(
              "pointer-events-auto mb-1 max-w-[14.5rem] rounded-2xl border border-primary/25 bg-card/92 px-3 py-1.5 text-xs leading-snug font-medium text-foreground shadow-md backdrop-blur-md transition-all",
              bubbleOnLeft ? "self-end" : "self-start",
            )}
          >
            <div className="flex items-start gap-1.5">
              <SparklesIcon className="mt-0.5 size-3.5 shrink-0 text-primary" aria-hidden="true" />
              <span>{pick(bubbleText)}</span>
            </div>
          </div>
        )}

        {/* Frameless 3D floating stage — drag directly to spin 360° in 3D, click to poke! */}
        <div
          role="button"
          tabIndex={0}
          aria-label={t("Nhân vật Cica 3D — kéo để xoay 360°, bấm để tương tác", "Cica 3D companion — drag to spin 360°, click to interact")}
          onPointerDown={handleSpinPointerDown}
          onPointerMove={handleSpinPointerMove}
          onPointerUp={handleSpinPointerUp}
          onPointerCancel={handleSpinPointerUp}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") {
              e.preventDefault();
              const reaction = selectPokeReaction(pokeCountRef.current);
              pokeCountRef.current += 1;
              setOverrideClip(reaction.clip);
              setOverrideNonce((n) => n + 1);
              showBubble(reaction.line, 4400);
            }
          }}
          className={cn(
            "pointer-events-auto relative h-[164px] w-[132px] touch-none select-none md:h-[218px] md:w-[176px]",
            isSpinning || isMoving ? "cursor-grabbing scale-[1.03]" : "cursor-grab",
            "transition-transform duration-150 focus-visible:rounded-full focus-visible:ring-2 focus-visible:ring-primary focus-visible:outline-none",
          )}
        >
          {errorReason ? (
            <div className="flex h-full w-full flex-col items-center justify-center gap-1.5 rounded-full border border-dashed border-primary/35 bg-card/85 p-3 text-center shadow-sm backdrop-blur-md">
              <LeafIcon className="size-5 text-primary" />
              <p className="text-xs text-muted-foreground">
                {errorReason === "load" ? t("Lỗi tải 3D", "3D load error") : t("Thiếu WebGL", "No WebGL")}
              </p>
              <Button type="button" size="sm" variant="outline" className="h-7 text-xs" onClick={handleRetry}>
                {t("Thử lại", "Retry")}
              </Button>
            </div>
          ) : (
            <>
              <CicaCanvas3D
                key={retryKey}
                mood={mood}
                isTyping={isTyping}
                overrideClip={overrideClip}
                overrideNonce={overrideNonce}
                sparkleBurstNonce={sparkleBurstNonce}
                spinYaw={spinYaw}
                spinPitch={spinPitch}
                flightRef={flightTelemetryRef}
                reducedMotion={reducedMotion}
                onReady={() => setReady(true)}
                onError={setErrorReason}
              />
              {!ready && (
                <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
                  <span className="grid size-11 animate-pulse place-items-center rounded-full bg-primary/15 text-primary shadow-sm backdrop-blur-sm">
                    <LeafIcon className="size-5" />
                  </span>
                </div>
              )}
            </>
          )}
        </div>

        {/* Subtle hover pill controls: Move handle + Float/Park + Reset angle + Hide */}
        <div
          className={cn(
            "pointer-events-auto mt-0.5 flex items-center gap-0.5 rounded-full border border-border/70 bg-card/90 px-1.5 py-0.5 shadow-sm backdrop-blur-md transition-opacity duration-200",
            "opacity-85 md:opacity-0 md:group-hover:opacity-100 md:group-focus-within:opacity-100",
          )}
        >
          <Button
            type="button"
            size="icon"
            variant="ghost"
            onPointerDown={handleMovePointerDown}
            onPointerMove={handleMovePointerMove}
            onPointerUp={handleMovePointerUp}
            onPointerCancel={handleMovePointerUp}
            className="size-6 cursor-move touch-none rounded-full text-muted-foreground hover:text-foreground"
            aria-label={t("Kéo di chuyển vị trí Cica", "Drag to move Cica")}
            title={t("Kéo để dắt Cica sang chỗ khác", "Drag to move Cica")}
          >
            <MoveIcon className="size-3" />
          </Button>
          <Button
            type="button"
            size="sm"
            variant="ghost"
            className="h-6 gap-1 rounded-full px-2 text-xs text-muted-foreground hover:text-foreground"
            onClick={() => setRoaming((r) => !r)}
            title={roaming ? t("Cho Cica đậu yên một chỗ", "Park Cica in place") : t("Cho Cica bay tự do", "Let Cica float freely")}
          >
            {roaming ? <PinIcon className="size-3" /> : <WindIcon className="size-3 text-primary" />}
            <span>{roaming ? t("Đậu yên", "Park") : t("Bay tự do", "Float")}</span>
          </Button>
          {(Math.abs(spinYaw) > 0.05 || Math.abs(spinPitch) > 0.05) && (
            <Button
              type="button"
              size="icon"
              variant="ghost"
              className="size-6 rounded-full text-muted-foreground hover:text-foreground"
              onClick={() => {
                setSpinYaw(0);
                setSpinPitch(0);
              }}
              aria-label={t("Xoay Cica về chính diện", "Reset Cica angle")}
              title={t("Xoay về chính diện", "Reset angle")}
            >
              <RotateCcwIcon className="size-3" />
            </Button>
          )}
          <Button
            type="button"
            size="icon"
            variant="ghost"
            className="size-6 rounded-full text-muted-foreground hover:text-foreground"
            onClick={onHide}
            aria-label={t("Ẩn Cica", "Hide Cica")}
            title={t("Ẩn Cica", "Hide Cica")}
          >
            <EyeOffIcon className="size-3" />
          </Button>
        </div>
      </div>
    </div>
  );
}
