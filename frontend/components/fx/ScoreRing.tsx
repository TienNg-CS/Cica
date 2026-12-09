"use client";

// Circular gauge that draws itself up to the score, with the number counting up in the middle.

import { animate, useMotionValue, useReducedMotion, useTransform } from "motion/react";
import { useEffect } from "react";

import { m } from "@/components/motion";
import { usePrefs } from "@/lib/prefs";
import { LEVEL_VAR, level } from "@/lib/score";

export function ScoreRing({ value, label, size = 132 }: { value: number; label?: string; size?: number }) {
  const deviceReduce = useReducedMotion();
  const { prefs } = usePrefs();
  const still = deviceReduce || prefs.motion === "reduce";
  const progress = useMotionValue(still ? value : 0);
  const shown = useTransform(progress, (v) => Math.round(v));
  const length = useTransform(progress, (v) => v / 100);

  useEffect(() => {
    if (still) {
      progress.set(value);
      return;
    }
    const controls = animate(progress, value, { duration: 1.4, ease: [0.22, 1, 0.36, 1], delay: 0.25 });
    return () => controls.stop();
  }, [value, still, progress]);

  const stroke = 10;
  const r = (size - stroke) / 2;
  return (
    <div className="relative grid place-items-center" style={{ width: size, height: size }} data-testid="score-ring" role="img" aria-label={`${value}/100${label ? `, ${label}` : ""}`}>
      <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} className="-rotate-90">
        <circle cx={size / 2} cy={size / 2} r={r} fill="none" strokeWidth={stroke} className="stroke-foreground/10" />
        <m.circle
          cx={size / 2}
          cy={size / 2}
          r={r}
          fill="none"
          strokeWidth={stroke}
          strokeLinecap="round"
          stroke={LEVEL_VAR[level(value)]}
          style={{ pathLength: length }}
        />
      </svg>
      <div className="absolute inset-0 grid place-content-center text-center" aria-hidden="true">
        <m.span className="num text-4xl leading-none font-bold tracking-tight">{shown}</m.span>
        <span className="mt-1 text-[0.7rem] font-medium text-muted-foreground">/100</span>
      </div>
    </div>
  );
}
