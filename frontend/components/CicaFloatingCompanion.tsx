"use client";

import { EyeOffIcon, LeafIcon, PinIcon, SparklesIcon, WindIcon } from "lucide-react";
import dynamic from "next/dynamic";
import { useEffect, useRef, useState } from "react";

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
  celebrationNonce: number;
  visible: boolean;
  onHide: () => void;
}

export function CicaFloatingCompanion({
  mood,
  isTyping,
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
  const [bubbleText, setBubbleText] = useState<BilingualText | null>(null);
  const [bubbleVisible, setBubbleVisible] = useState(false);
  const [facingYaw, setFacingYaw] = useState(0);
  const [isDragging, setIsDragging] = useState(false);

  const wrapperRef = useRef<HTMLDivElement>(null);
  const pokeCountRef = useRef(0);
  const lastCelebrationRef = useRef(celebrationNonce);
  const bubbleTimerRef = useRef<number | null>(null);

  // Floating physics refs (imperative DOM transform for silky 60fps with zero React re-renders)
  const posRef = useRef<PointerPoint>({ x: 0, y: 0 });
  const targetRef = useRef<PointerPoint>({ x: 0, y: 0 });
  const initializedRef = useRef(false);
  const waypointIdxRef = useRef(0);
  const draggingRef = useRef(false);
  const dragStartPointerRef = useRef<PointerPoint | null>(null);
  const dragStartPosRef = useRef<PointerPoint>({ x: 0, y: 0 });
  const roamingRef = useRef(roaming);
  const moodRef = useRef(mood);
  const isTypingRef = useRef(isTyping);
  roamingRef.current = roaming;
  moodRef.current = mood;
  isTypingRef.current = isTyping;

  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    setOsReducedMotion(mq.matches);
    const onChange = (e: MediaQueryListEvent) => setOsReducedMotion(e.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  const reducedMotion = shouldReduceCicaMotion(osReducedMotion, prefs.motion);
  const reducedMotionRef = useRef(reducedMotion);
  reducedMotionRef.current = reducedMotion;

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

  // Update speech bubble automatically on meaningful mood changes
  useEffect(() => {
    if (!visible) return;
    if (mood === "thinking") {
      showBubble(cicaStatusCopy("thinking"), 0);
    } else if (mood === "alert") {
      showBubble(cicaStatusCopy("alert"), 6500);
    } else if (mood === "replied") {
      showBubble(cicaStatusCopy("replied"), 4200);
    } else if (mood === "greeting") {
      showBubble(cicaStatusCopy("greeting"), 4800);
    }
  }, [mood, visible]);

  // Play Cica Happy when user completes Skin Quiz or starts a fresh celebration
  useEffect(() => {
    if (celebrationNonce === lastCelebrationRef.current) return;
    lastCelebrationRef.current = celebrationNonce;
    setOverrideClip("Cica Happy");
    setOverrideNonce((n) => n + 1);
    showBubble(
      {
        vi: "Tuyệt vời! Cica đã ghi nhớ hồ sơ làn da của cậu rồi!",
        en: "Awesome! Cica saved your skin profile!",
      },
      4800,
    );
  }, [celebrationNonce]);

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
        initializedRef.current = true;
      } else {
        posRef.current = clampFloatPosition(posRef.current, vp, sz);
        targetRef.current = clampFloatPosition(targetRef.current, vp, sz);
      }
    };

    initPosition();

    const pickNextWaypoint = () => {
      if (draggingRef.current || !roamingRef.current || reducedMotionRef.current) return;
      const vp = { width: window.innerWidth, height: window.innerHeight };
      const sz = getWidgetSize();
      const waypoints = computeFloatWaypoints(vp, sz);

      // When typing, gently park near the bottom-right next to the composer
      if (isTypingRef.current) {
        waypointIdxRef.current = 0;
        targetRef.current = waypoints[0];
        return;
      }

      waypointIdxRef.current = (waypointIdxRef.current + 1) % waypoints.length;
      targetRef.current = waypoints[waypointIdxRef.current];
    };

    const patrolInterval = window.setInterval(pickNextWaypoint, 9500);
    const onResize = () => initPosition();
    window.addEventListener("resize", onResize);

    let rafId = 0;
    let lastTs = performance.now();
    let lastYawUpdate = 0;

    const tick = (now: number) => {
      rafId = window.requestAnimationFrame(tick);
      const dt = Math.min((now - lastTs) / 1000, 0.05);
      lastTs = now;
      const tSec = now / 1000;

      const el = wrapperRef.current;
      if (!el) return;

      let bankDeg = 0;
      if (!draggingRef.current) {
        const speed = moodRef.current === "thinking" ? 2.4 : 1.35;
        const factor = reducedMotionRef.current ? 1 : Math.min(1, dt * speed);
        const dx = targetRef.current.x - posRef.current.x;
        const dy = targetRef.current.y - posRef.current.y;
        posRef.current.x += dx * factor;
        posRef.current.y += dy * factor;

        if (!reducedMotionRef.current) {
          bankDeg = Math.max(-6, Math.min(6, dx * 0.025));
          if (now - lastYawUpdate > 140) {
            lastYawUpdate = now;
            const desiredYaw = Math.abs(dx) > 12 ? (dx > 0 ? 0.34 : -0.34) : posRef.current.x < window.innerWidth * 0.45 ? 0.2 : -0.16;
            setFacingYaw(desiredYaw);
          }
        }
      }

      const bobY =
        reducedMotionRef.current || draggingRef.current
          ? 0
          : Math.sin(tSec * (moodRef.current === "thinking" ? 2.8 : 1.85)) * 7;

      el.style.transform = `translate3d(${Math.round(posRef.current.x)}px, ${Math.round(posRef.current.y + bobY)}px, 0) rotate(${bankDeg.toFixed(2)}deg)`;
    };

    rafId = window.requestAnimationFrame(tick);

    return () => {
      window.cancelAnimationFrame(rafId);
      window.clearInterval(patrolInterval);
      window.removeEventListener("resize", onResize);
    };
  }, [visible]);

  if (!visible) return null;

  const handlePointerDown = (e: React.PointerEvent<HTMLDivElement>) => {
    if (e.pointerType === "mouse" && e.button !== 0) return;
    e.currentTarget.setPointerCapture(e.pointerId);
    draggingRef.current = true;
    setIsDragging(true);
    dragStartPointerRef.current = { x: e.clientX, y: e.clientY };
    dragStartPosRef.current = { ...posRef.current };
  };

  const handlePointerMove = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!draggingRef.current || !dragStartPointerRef.current) return;
    const dx = e.clientX - dragStartPointerRef.current.x;
    const dy = e.clientY - dragStartPointerRef.current.y;
    const mobile = window.innerWidth < 768;
    const sz = mobile ? { width: 132, height: 164 } : { width: 176, height: 218 };
    const next = clampFloatPosition(
      { x: dragStartPosRef.current.x + dx, y: dragStartPosRef.current.y + dy },
      { width: window.innerWidth, height: window.innerHeight },
      sz,
    );
    posRef.current = next;
    targetRef.current = next;
  };

  const handlePointerUp = (e: React.PointerEvent<HTMLDivElement>) => {
    if (!draggingRef.current) return;
    const start = dragStartPointerRef.current;
    draggingRef.current = false;
    setIsDragging(false);
    dragStartPointerRef.current = null;

    if (start && isClickNotDrag(start, { x: e.clientX, y: e.clientY }, 8)) {
      const reaction = selectPokeReaction(pokeCountRef.current);
      pokeCountRef.current += 1;
      setOverrideClip(reaction.clip);
      setOverrideNonce((n) => n + 1);
      showBubble(reaction.line, 4400);
    } else {
      // User intentionally dragged Cica to a new spot: park her there so she doesn't drift away immediately
      setRoaming(false);
    }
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

        {/* Frameless 3D floating stage (no box border!) */}
        <div
          role="button"
          tabIndex={0}
          aria-label={t("Nhân vật Cica 3D — bấm để tương tác hoặc kéo để di chuyển", "Cica 3D companion — click to interact or drag to move")}
          onPointerDown={handlePointerDown}
          onPointerMove={handlePointerMove}
          onPointerUp={handlePointerUp}
          onPointerCancel={handlePointerUp}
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
            isDragging ? "cursor-grabbing scale-[1.03]" : "cursor-grab",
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
                facingYaw={facingYaw}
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

        {/* Subtle hover pill controls: Float/Park + Hide */}
        <div
          className={cn(
            "pointer-events-auto mt-0.5 flex items-center gap-1 rounded-full border border-border/70 bg-card/88 px-1.5 py-0.5 shadow-sm backdrop-blur-md transition-opacity duration-200",
            "opacity-85 md:opacity-0 md:group-hover:opacity-100 md:group-focus-within:opacity-100",
          )}
        >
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
