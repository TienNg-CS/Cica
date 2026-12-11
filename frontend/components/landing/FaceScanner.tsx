"use client";

// The hero visual, as in the reference: a face clip whose skin-scan boxes appear one by one
// (a dot blinks, a corner grows, the box closes, a label decodes inside) and then follow the face.
//
// The scan boxes are part of the clip itself, so they sit exactly on the face with no overlay
// drift. The page writes only the labels (Vietnamese or English), placed each video frame from
// the recorded box positions. Media in /landing/ (made by frontend/scripts/landing/face_clips.py):
//   face-intro.mp4 / .webp  played once: clean face, then the scan
//   face-loop.mp4 / .webp   the settled part, back and forth, looped
//   face-hero-track.json    box rectangles per clip frame and when each label starts
// The clips are on pure white and drawn with multiply over the page colour, so their edges vanish.

import { useReducedMotion } from "motion/react";
import { useEffect, useRef, useState } from "react";

import { m } from "@/components/motion";
import { useI18n } from "@/lib/i18n";
import { cn } from "@/lib/utils";

import { EASE_OUT } from "./anim";

const INTRO = "/landing/face-intro.mp4";
const INTRO_POSTER = "/landing/face-intro.webp";
const LOOP = "/landing/face-loop.mp4";
const LOOP_POSTER = "/landing/face-loop.webp";
const TRACK = "/landing/face-hero-track.json";

/** Labels for the forehead, eye and cheek boxes, two lines each like the reference. */
const LABELS: { vi: [string, string]; en: [string, string] }[] = [
  { vi: ["Da dầu", "/ Bóng nhờn"], en: ["Oiliness", "/ Shine"] },
  { vi: ["Nếp nhăn", "nhỏ"], en: ["Fine", "Lines"] },
  { vi: ["Lỗ chân", "lông to"], en: ["Enlarged", "Pores"] },
];
/** Clip frame where each label starts decoding (matches the reference's own timing). */
const LABEL_START = [20, 37, 44];
const DECODE_FRAMES = 13;
const GLYPHS = "ABCDEFGHIKLMNOPRSTUVXYabcdeghiklmnoprstuvy/";

type Box = [number, number, number, number] | null;
type Track = { fps: number; intro: number; loop: number[]; poster: number; boxes: Box[][] };

/** The label text part-way through decoding: resolved left to right, the rest random glyphs. */
function decoded(lines: [string, string], p: number, seed: number): [string, string] {
  if (p >= 1) return lines;
  const total = lines[0].length + lines[1].length;
  let idx = 0;
  return lines.map((line) =>
    Array.from(line)
      .map((ch) => {
        const at = idx++ / total;
        if (ch === " " || at < p * 1.25 - 0.25) return ch;
        return GLYPHS[(idx * 7 + seed * 13) % GLYPHS.length];
      })
      .join(""),
  ) as [string, string];
}

export function FaceScanner({ className }: { className?: string }) {
  const { locale, t } = useI18n();
  const reduce = useReducedMotion();
  const wrap = useRef<HTMLDivElement>(null);
  const intro = useRef<HTMLVideoElement>(null);
  const loop = useRef<HTMLVideoElement>(null);
  const labelEls = useRef<(HTMLDivElement | null)[]>([]);
  const [track, setTrack] = useState<Track | null>(null);
  const [missing, setMissing] = useState(false);
  // "intro" plays once, then "loop" takes over for good.
  const [phase, setPhase] = useState<"intro" | "loop">("intro");

  useEffect(() => {
    let cancelled = false;
    fetch(TRACK)
      .then((r) => (r.ok ? r.json() : null))
      .then((data) => {
        if (!cancelled && data && Array.isArray(data.boxes) && Array.isArray(data.loop)) setTrack(data);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, []);

  // Place and decode the labels for one clip frame.
  const draw = useRef<(frame: number) => void>(() => {});
  draw.current = (frame: number) => {
    if (!track) return;
    const boxes = track.boxes[Math.max(0, Math.min(track.boxes.length - 1, frame))];
    LABELS.forEach((label, k) => {
      const el = labelEls.current[k];
      if (!el) return;
      const box = boxes?.[k];
      const p = (frame - LABEL_START[k]) / DECODE_FRAMES;
      if (!box || p < 0) {
        el.style.opacity = "0";
        return;
      }
      const [x, y, w, h] = box;
      el.style.left = `${x * 100}%`;
      el.style.top = `${y * 100}%`;
      el.style.width = `${w * 100}%`;
      el.style.height = `${h * 100}%`;
      el.style.opacity = String(Math.min(1, p * 3));
      const text = decoded(label[locale === "en" ? "en" : "vi"], p, Math.floor(frame / 2));
      const spans = el.querySelectorAll("span");
      if (spans[0] && spans[0].textContent !== text[0]) spans[0].textContent = text[0];
      if (spans[1] && spans[1].textContent !== text[1]) spans[1].textContent = text[1];
    });
  };

  // Reduced motion: no playback, the settled poster with its labels.
  useEffect(() => {
    if (reduce && track) draw.current(track.poster);
  }, [reduce, track, locale]);

  // Follow whichever clip is playing, frame by frame.
  useEffect(() => {
    if (reduce || !track) return;
    const v = phase === "intro" ? intro.current : loop.current;
    if (!v) return;
    const toFrame = (time: number) => {
      const i = Math.max(0, Math.round(time * track.fps));
      return phase === "intro" ? Math.min(i, track.intro - 1) : track.loop[i % track.loop.length];
    };
    let id = 0;
    let stopped = false;
    if ("requestVideoFrameCallback" in v) {
      const onFrame = (_now: number, meta: { mediaTime: number }) => {
        if (stopped) return;
        draw.current(toFrame(meta.mediaTime));
        id = v.requestVideoFrameCallback(onFrame);
      };
      id = v.requestVideoFrameCallback(onFrame);
      draw.current(toFrame(v.currentTime));
      return () => {
        stopped = true;
        v.cancelVideoFrameCallback(id);
      };
    }
    const tick = () => {
      if (stopped) return;
      draw.current(toFrame((v as HTMLVideoElement).currentTime));
      id = requestAnimationFrame(tick);
    };
    id = requestAnimationFrame(tick);
    return () => {
      stopped = true;
      cancelAnimationFrame(id);
    };
  }, [phase, reduce, track]);

  // Start the intro once the blur-in has mostly settled; play only while the hero is on screen.
  useEffect(() => {
    const root = wrap.current;
    if (reduce || !root) return;
    let visible = false;
    let ready = false;
    const active = () => (phase === "intro" ? intro.current : loop.current);
    const sync = () => {
      const v = active();
      if (!v) return;
      if (visible && ready) v.play().catch(() => {});
      else v.pause();
    };
    const timer = window.setTimeout(() => {
      ready = true;
      sync();
    }, phase === "intro" ? 650 : 0);
    const io = new IntersectionObserver(
      ([entry]) => {
        visible = entry.isIntersecting;
        sync();
      },
      { threshold: 0.05 },
    );
    io.observe(root);
    return () => {
      window.clearTimeout(timer);
      io.disconnect();
    };
  }, [phase, reduce]);

  // Intro finished: the loop starts on the same frame, then replaces it.
  const onIntroEnded = () => {
    const v = loop.current;
    if (!v) return;
    v.play()
      .then(() => setPhase("loop"))
      .catch(() => setPhase("loop"));
  };

  const showLoop = reduce || phase === "loop";

  return (
    <div ref={wrap} className={cn("@container relative aspect-[4/5]", className)}>
      <m.div
        className="landing-video-mask absolute inset-0 bg-(--l-bg)"
        initial={{ opacity: 0, scale: 1.04, filter: "blur(14px)" }}
        animate={{ opacity: 1, scale: 1, filter: "blur(0px)" }}
        transition={{ duration: 1.1, ease: EASE_OUT }}
      >
        <video
          ref={loop}
          className={cn("absolute inset-0 size-full object-cover mix-blend-multiply", !showLoop && "invisible")}
          poster={LOOP_POSTER}
          src={reduce ? undefined : LOOP}
          muted
          loop
          playsInline
          preload={reduce ? "none" : "auto"}
          aria-hidden="true"
          tabIndex={-1}
          disablePictureInPicture
        />
        {!reduce && (
          <video
            ref={intro}
            className={cn("absolute inset-0 size-full object-cover mix-blend-multiply", showLoop && "invisible")}
            poster={INTRO_POSTER}
            src={INTRO}
            muted
            playsInline
            preload="auto"
            onEnded={onIntroEnded}
            onError={() => setMissing(true)}
            aria-hidden="true"
            tabIndex={-1}
            disablePictureInPicture
          />
        )}
      </m.div>
      {missing && process.env.NODE_ENV !== "production" && (
        <p className="absolute inset-x-6 top-1/2 -translate-y-1/2 rounded-2xl border border-dashed border-(--l-green)/30 bg-white/60 p-4 text-center text-xs text-(--l-muted)">
          Dev: {INTRO} {t("chưa có. Thêm video khuôn mặt vào public/landing/.", "is missing. Add the face clip to public/landing/.")}
        </p>
      )}
      <p className="sr-only">
        {t(
          "Khuôn mặt đang được AI quét da: dầu, nếp nhăn nhỏ, lỗ chân lông to.",
          "A face getting an AI skin scan: oiliness, fine lines, enlarged pores.",
        )}
      </p>

      {LABELS.map((label, k) => (
        <div
          key={label.en[0]}
          ref={(el) => {
            labelEls.current[k] = el;
          }}
          aria-hidden="true"
          className="pointer-events-none absolute"
          style={{ opacity: 0 }}
        >
          <p className="absolute bottom-[7%] left-[8.5%] text-[length:max(7px,1.5cqw)] leading-[1.08] font-semibold tracking-[-0.01em] whitespace-nowrap text-white [text-shadow:0_0_2px_rgba(0,0,0,0.18)]">
            <span className="block" />
            <span className="block" />
          </p>
        </div>
      ))}
    </div>
  );
}
