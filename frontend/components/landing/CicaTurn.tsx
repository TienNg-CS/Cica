"use client";

// Cica twirling on the spot, driven by scroll: `frame` runs from 0 (three-quarter view, smiling)
// through her back to FRAMES - 1 (facing you, standing still). The frames are transparent WebP
// rendered from the 4K-texture mascot model (scripts/landing/cica-turn) and drawn on a canvas at
// the screen's pixel density, so the figure stays sharp; frames load near the viewport, coarse
// ones first, and the nearest loaded frame is shown until the exact one arrives. The canvas can take any size: the figure is fitted inside
// it, centred and standing on its bottom edge.

import { useMotionValueEvent, useReducedMotion, type MotionValue } from "motion/react";
import { useEffect, useRef } from "react";

import { cn } from "@/lib/utils";

export const CICA_TURN_FRAMES = 31;
const WIDTH = 900;
const HEIGHT = 1269;
const src = (i: number) => `/landing/cica-turn/${String(i).padStart(2, "0")}.webp`;

/** Load order: ends first, then every 8th, 4th, 2nd frame, then the rest. */
function loadOrder(count: number) {
  const order = [0, count - 1];
  for (const step of [8, 4, 2, 1]) {
    for (let i = 0; i < count; i += step) if (!order.includes(i)) order.push(i);
  }
  return order;
}

export function CicaTurn({ frame, label, className }: { frame: MotionValue<number>; label: string; className?: string }) {
  const reduce = useReducedMotion();
  const canvas = useRef<HTMLCanvasElement>(null);
  const images = useRef<(HTMLImageElement | null)[]>(Array(CICA_TURN_FRAMES).fill(null));
  const shown = useRef(-1);
  const raf = useRef(0);

  const target = () =>
    reduce ? CICA_TURN_FRAMES - 1 : Math.max(0, Math.min(CICA_TURN_FRAMES - 1, Math.round(frame.get())));

  const paint = (force = false) => {
    const c = canvas.current;
    if (!c) return;
    const want = target();
    // nearest frame that has loaded
    let pick = -1;
    for (let d = 0; d < CICA_TURN_FRAMES && pick < 0; d++) {
      if (images.current[want - d]) pick = want - d;
      else if (images.current[want + d]) pick = want + d;
    }
    if (pick < 0 || (pick === shown.current && !force)) return;
    const ctx = c.getContext("2d");
    if (!ctx) return;
    ctx.imageSmoothingQuality = "high";
    ctx.clearRect(0, 0, c.width, c.height);
    // contain, centred, standing on the bottom edge
    const scale = Math.min(c.width / WIDTH, c.height / HEIGHT);
    const w = WIDTH * scale;
    const h = HEIGHT * scale;
    ctx.drawImage(images.current[pick]!, (c.width - w) / 2, c.height - h, w, h);
    shown.current = pick;
  };
  const schedule = () => {
    cancelAnimationFrame(raf.current);
    raf.current = requestAnimationFrame(() => paint());
  };

  useMotionValueEvent(frame, "change", schedule);

  // Canvas backing store follows its CSS size and the pixel density.
  useEffect(() => {
    const c = canvas.current;
    if (!c) return;
    const fit = () => {
      const dpr = Math.min(window.devicePixelRatio || 1, 2.5);
      const w = Math.round(c.clientWidth * dpr);
      const h = Math.round(c.clientHeight * dpr);
      if (w && h && (c.width !== w || c.height !== h)) {
        c.width = w;
        c.height = h;
        paint(true);
      }
    };
    fit();
    const ro = new ResizeObserver(fit);
    ro.observe(c);
    return () => ro.disconnect();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Load the frames once the section comes near.
  useEffect(() => {
    const c = canvas.current;
    if (!c) return;
    let cancelled = false;
    const start = () => {
      const order = reduce ? [CICA_TURN_FRAMES - 1] : loadOrder(CICA_TURN_FRAMES);
      let next = 0;
      // a few requests at a time so the coarse frames land first
      const pump = () => {
        if (cancelled || next >= order.length) return;
        const i = order[next++];
        const img = new Image();
        img.decoding = "async";
        img.src = src(i);
        img
          .decode()
          .then(() => {
            if (cancelled) return;
            images.current[i] = img;
            paint(true);
          })
          .catch(() => {})
          .finally(pump);
      };
      for (let k = 0; k < 4; k++) pump();
    };
    const io = new IntersectionObserver(
      ([entry]) => {
        if (entry.isIntersecting) {
          io.disconnect();
          start();
        }
      },
      { rootMargin: "900px 0px" },
    );
    io.observe(c);
    return () => {
      cancelled = true;
      io.disconnect();
      cancelAnimationFrame(raf.current);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [reduce]);

  return (
    <canvas
      ref={canvas}
      role="img"
      aria-label={label}
      width={WIDTH}
      height={HEIGHT}
      className={cn("block", className)}
    />
  );
}
