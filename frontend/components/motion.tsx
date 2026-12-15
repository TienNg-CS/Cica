"use client";

// Shared animation setup (Motion). Components use `m.*` elements; the animation features are
// loaded lazily once, here. People who turn on "reduce motion" get no movement, only fades.

import { AnimatePresence, LayoutGroup, LazyMotion, MotionConfig, type Transition } from "motion/react";
import * as m from "motion/react-m";
import type { ReactNode } from "react";

import { usePrefs } from "@/lib/prefs";

const loadFeatures = () => import("@/lib/motion-features").then((mod) => mod.default);

/** Quick, soft easing used everywhere so the app feels consistent. */
export const EASE: Transition = { duration: 0.22, ease: [0.22, 1, 0.36, 1] };
export const SPRING: Transition = { type: "spring", stiffness: 520, damping: 40, mass: 0.8 };

export function MotionProvider({ children }: { children: ReactNode }) {
  // "Reduce motion" can also be chosen in Account > Preferences, on top of the device setting.
  const { prefs } = usePrefs();
  return (
    <LazyMotion features={loadFeatures} strict>
      <MotionConfig reducedMotion={prefs.motion === "reduce" ? "always" : "user"} transition={EASE}>
        <LayoutGroup id="cica-app">{children}</LayoutGroup>
      </MotionConfig>
    </LazyMotion>
  );
}

/** Height-animated show/hide for expandable details. */
export function Collapse({ open, children, className, id }: { open: boolean; children: ReactNode; className?: string; id?: string }) {
  return (
    <AnimatePresence initial={false}>
      {open && (
        <m.div
          id={id}
          key="collapse"
          className={className}
          style={{ overflow: "hidden" }}
          initial={{ height: 0, opacity: 0 }}
          animate={{ height: "auto", opacity: 1 }}
          exit={{ height: 0, opacity: 0 }}
        >
          {children}
        </m.div>
      )}
    </AnimatePresence>
  );
}

/** Content that slides in slightly when it appears (tab panels, page sections). */
export function FadeIn({ children, className, delay = 0 }: { children: ReactNode; className?: string; delay?: number }) {
  return (
    <m.div className={className} initial={{ opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }} transition={{ ...EASE, delay }}>
      {children}
    </m.div>
  );
}

export { AnimatePresence, m };
