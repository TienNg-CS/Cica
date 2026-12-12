"use client";

// Small animation pieces for the landing page: blur-in letters, numbers that count up and a
// media-query hook. Screen readers get the final text once; the animated copy is hidden from them.

import { animate, useInView, useReducedMotion } from "motion/react";
import { useEffect, useRef, useState } from "react";

import { m } from "@/components/motion";
import { cn } from "@/lib/utils";

export const EASE_OUT = [0.22, 1, 0.36, 1] as const;

interface BlurProps {
  text: string;
  className?: string;
  delay?: number;
  /** Seconds between letters. */
  stagger?: number;
  /** Start when scrolled into view instead of on load. */
  inView?: boolean;
}

/** Letters sharpen in one after another from the left, like the reference headline. */
export function BlurLetters({ text, className, delay = 0, stagger = 0.026, inView = false }: BlurProps) {
  const words = text.normalize("NFC").split(" ");
  let index = 0;
  const shown = { opacity: 1, filter: "blur(0px)", x: 0 };
  return (
    <span className={className}>
      <span className="sr-only">{text}</span>
      <span aria-hidden="true">
        {words.map((word, w) => (
          <span key={`${word}-${w}`}>
            <span className="inline-block whitespace-nowrap">
              {Array.from(word).map((ch, c) => {
                const i = index++;
                return (
                  <m.span
                    key={`${ch}-${c}`}
                    className="inline-block"
                    initial={{ opacity: 0, filter: "blur(12px)", x: -6 }}
                    {...(inView ? { whileInView: shown, viewport: { once: true, amount: 0.8 } } : { animate: shown })}
                    transition={{ duration: 0.6, ease: EASE_OUT, delay: delay + i * stagger }}
                  >
                    {ch}
                  </m.span>
                );
              })}
            </span>
            {w < words.length - 1 ? " " : ""}
          </span>
        ))}
      </span>
    </span>
  );
}

/** A block that fades up out of a blur when it scrolls into view (or on load). */
export function BlurIn({
  children,
  className,
  delay = 0,
  inView = true,
  y = 14,
}: {
  children: React.ReactNode;
  className?: string;
  delay?: number;
  inView?: boolean;
  y?: number;
}) {
  const shown = { opacity: 1, filter: "blur(0px)", y: 0 };
  return (
    <m.div
      className={className}
      initial={{ opacity: 0, filter: "blur(10px)", y }}
      {...(inView ? { whileInView: shown, viewport: { once: true, amount: 0.4 } } : { animate: shown })}
      transition={{ duration: 0.8, ease: EASE_OUT, delay }}
    >
      {children}
    </m.div>
  );
}

/** A number that counts up from zero, formatted for the reader's language. */
export function CountUp({
  to,
  locale,
  suffix = "",
  delay = 0,
  duration = 1.4,
  inView = false,
  className,
}: {
  to: number;
  locale: string;
  suffix?: string;
  delay?: number;
  duration?: number;
  inView?: boolean;
  className?: string;
}) {
  const ref = useRef<HTMLSpanElement>(null);
  const seen = useInView(ref, { once: true, amount: 0.6 });
  const reduce = useReducedMotion();
  const done = useRef(false);
  const format = (v: number) => new Intl.NumberFormat(locale).format(Math.round(v)) + suffix;
  const ready = inView ? seen : true;

  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    // Count once; afterwards (a language switch, say) only reformat the final number.
    if (reduce || done.current) {
      el.textContent = format(to);
      return;
    }
    if (!ready) return;
    const controls = animate(0, to, {
      duration,
      delay,
      ease: [0.16, 1, 0.3, 1],
      onUpdate: (v) => {
        el.textContent = format(v);
      },
      onComplete: () => {
        done.current = true;
      },
    });
    return () => controls.stop();
    // format depends only on locale and suffix
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [to, locale, suffix, delay, duration, ready, reduce]);

  return (
    <span className={cn("tabular-nums", className)}>
      <span className="sr-only">{format(to)}</span>
      <span ref={ref} aria-hidden="true">
        {format(0)}
      </span>
    </span>
  );
}

/** True while the media query matches (false during the server render). */
export function useMediaQuery(query: string) {
  const [match, setMatch] = useState(false);
  useEffect(() => {
    const mq = window.matchMedia(query);
    const update = () => setMatch(mq.matches);
    update();
    mq.addEventListener("change", update);
    return () => mq.removeEventListener("change", update);
  }, [query]);
  return match;
}
