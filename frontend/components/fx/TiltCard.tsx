"use client";

// A card that leans towards the pointer in 3D, with a soft light following it.
// Off for touch screens and when reduced motion is requested.

import { useMotionTemplate, useMotionValue, useReducedMotion, useSpring, useTransform } from "motion/react";
import type { MouseEvent, ReactNode } from "react";

import { m } from "@/components/motion";
import { usePrefs } from "@/lib/prefs";
import { cn } from "@/lib/utils";

export function TiltCard({ children, className, max = 10 }: { children: ReactNode; className?: string; max?: number }) {
  const deviceReduce = useReducedMotion();
  const { prefs } = usePrefs();
  const still = deviceReduce || prefs.motion === "reduce";
  const x = useMotionValue(0.5);
  const y = useMotionValue(0.5);
  const spring = { stiffness: 180, damping: 18, mass: 0.6 };
  const rotateY = useSpring(useTransform(x, [0, 1], [-max, max]), spring);
  const rotateX = useSpring(useTransform(y, [0, 1], [max, -max]), spring);
  const glareX = useTransform(x, (v) => `${v * 100}%`);
  const glareY = useTransform(y, (v) => `${v * 100}%`);
  const glare = useMotionTemplate`radial-gradient(420px circle at ${glareX} ${glareY}, rgba(255,255,255,0.22), transparent 55%)`;

  const onMove = (e: MouseEvent<HTMLDivElement>) => {
    if (still) return;
    const r = e.currentTarget.getBoundingClientRect();
    x.set((e.clientX - r.left) / r.width);
    y.set((e.clientY - r.top) / r.height);
  };
  const reset = () => {
    x.set(0.5);
    y.set(0.5);
  };

  return (
    <div className={cn("[perspective:1100px]", className)} onMouseMove={onMove} onMouseLeave={reset} data-testid="tilt-card">
      <m.div style={still ? undefined : { rotateX, rotateY, transformStyle: "preserve-3d" }} className="relative will-change-transform">
        {children}
        {!still && <m.div aria-hidden="true" className="pointer-events-none absolute inset-0 rounded-xl" style={{ background: glare }} />}
      </m.div>
    </div>
  );
}
